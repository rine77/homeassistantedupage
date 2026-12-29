import json
import logging
import re

import requests

from edupage_api import Edupage as APIEdupage
from edupage_api import LoginSession
from edupage_api.exceptions import (
    BadCredentialsException,
    InsufficientPermissionsException,
    InvalidMealsData,
    NotParentException,
)
from edupage_api.lunches import Lunches, Meals

from homeassistant.helpers.update_coordinator import UpdateFailed

_LOGGER = logging.getLogger(__name__)


class EdupageSessionExpired(UpdateFailed):
    """Raised when the stored PHPSESSID is invalid/expired.

    Subclass of UpdateFailed so the DataUpdateCoordinator still treats it as a
    failed update, but it can be caught separately in __init__ to trigger
    Home Assistant's reauthentication flow.
    """


class EdupageChildContextError(UpdateFailed):
    """Raised when the configured student's server context cannot be verified."""


class Edupage:
    """Async wrapper around the edupage-api library.

    Runtime polling is deliberately session-only: a fresh PHPSESSID obtained
    during the config flow (after 2FA) is reused via `LoginSession.reload_data`.
    We never call `api.login()` at runtime so a 2FA prompt is never re-triggered
    by the 30-minute coordinator poll. If the stored session turns out to be
    expired we signal that with EdupageSessionExpired so the integration can
    start the reauth flow.
    """

    def __init__(self, hass, sessionid=""):
        self.hass = hass
        self.sessionid = sessionid
        self.api = APIEdupage()
        self.verify_server_marker = False
        self.grades_attributable = True

    @staticmethod
    def _sent_session_values(jar, url: str) -> list[str]:
        """PHPSESSID values ``requests`` would send for this URL with this jar."""
        request = requests.Request("GET", url).prepare()
        header = requests.cookies.get_cookie_header(jar, request) or ""
        return [
            value
            for part in header.split(";")
            for name, _, value in [part.strip().partition("=")]
            if name == "PHPSESSID" and value
        ]

    def current_session_id(self, subdomain, stale_id=None):
        """Return the PHPSESSID this client would send - only when unambiguous.

        No domain or path matching is re-implemented here: the decision is made
        by asking ``requests`` which cookies it would send, using a copy of the
        jar. The copy is only adopted if removing exactly one known-stale cookie
        leaves precisely one session value.
        """
        url = f"https://{subdomain}.edupage.org/user"
        jar = self.api.session.cookies
        try:
            values = self._sent_session_values(jar, url)
        except Exception:  # noqa: BLE001 - malformed subdomain means "unknown"
            return None

        if len(values) == 1:
            return values[0]
        if not values or not stale_id or stale_id not in values:
            return None

        # Candidate removals: drop one cookie with the known stale value and see
        # whether the resulting request carries exactly one session value.
        resolutions: list[tuple[object, object]] = []
        for entry in [cookie for cookie in jar if cookie.name == "PHPSESSID"]:
            if entry.value != stale_id:
                continue
            trial = requests.cookies.RequestsCookieJar()
            for cookie in jar:
                if cookie is not entry:
                    trial.set_cookie(cookie)
            try:
                remaining = self._sent_session_values(trial, url)
            except Exception:  # noqa: BLE001
                continue
            if len(remaining) == 1:
                resolutions.append((entry, remaining[0], trial))

        if len(resolutions) != 1:
            _LOGGER.debug(
                "EDUPAGE %s possible ways to resolve the stale session; leaving it",
                len(resolutions),
            )
            return None

        _entry, resolved_value, trial = resolutions[0]
        # Verify the prepared request one final time, then adopt that exact jar.
        if self._sent_session_values(trial, url) != [resolved_value]:
            return None
        self.api.session.cookies = trial
        return resolved_value

    def _load_session(self, subdomain, sessionid, username):
        """Reload a stored EduPage session synchronously."""
        login = LoginSession(self.api)
        login.reload_data(subdomain, sessionid, username)

    async def logout(self):
        """Invalidate the session on the EduPage server.

        Only safe once the entry is being removed: the stored PHPSESSID is the
        integration's credential, so logging out while the entry is still loaded
        would force a full reauthentication on the next poll.
        """
        await self.hass.async_add_executor_job(self.api.logout)
        self.sessionid = ""

    async def login(self, username, subdomain, sessionid):
        """Load the stored session. Never starts username/password login."""
        self.sessionid = sessionid
        try:
            await self.hass.async_add_executor_job(
                self._load_session, subdomain, sessionid, username
            )
            if not self.api.is_logged_in:
                _LOGGER.error(
                    "EDUPAGE stored session is invalid or expired; "
                    "re-authenticate to refresh it."
                )
                raise EdupageSessionExpired(
                    "EduPage session expired; please re-authenticate."
                )
            _LOGGER.debug("EDUPAGE session loaded for %s@%s", username, subdomain)
            return True
        except EdupageSessionExpired:
            # Our own expiration signal must pass through untouched so the
            # integration can start the reauthentication flow. Do not let the
            # broad handler below convert it into a generic UpdateFailed.
            raise
        except BadCredentialsException as e:
            _LOGGER.error(
                "EDUPAGE stored session is invalid or expired: %s. "
                "Re-authenticate to refresh the session.",
                e,
            )
            raise EdupageSessionExpired(
                "EduPage session invalid/expired; please re-authenticate the "
                "integration to refresh it."
            ) from e
        except IndexError as e:
            # LoginSession.reload_data() raises IndexError on a real
            # installation when the stored session is expired
            # (homeassistantedupage#70). Treat it
            # as an expired session so the reauthentication flow starts again.
            _LOGGER.error(
                "EDUPAGE stored session could not be reloaded (expired): %s. "
                "Re-authenticate to refresh the session.",
                e,
            )
            raise EdupageSessionExpired(
                "EduPage session invalid/expired; please re-authenticate the "
                "integration to refresh it."
            ) from e
        except Exception as e:  # noqa: BLE001
            _LOGGER.error("EDUPAGE unexpected session-load error: %s", e)
            raise UpdateFailed(f"EduPage session load failed: {e}") from e

    async def get_classes(self):
        try:
            return await self.hass.async_add_executor_job(self.api.get_classes)
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(f"EDUPAGE error updating get_classes() data from API: {e}")

    async def get_grades(self):
        try:
            return await self.hass.async_add_executor_job(self.api.get_grades)
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(f"EDUPAGE error updating get_grades() data from API: {e}")

    def _get_text_grades(self, _student):
        """Read text grades for the already selected and verified child."""
        return self.api.get_text_grades()

    async def get_text_grades(self, student):
        """Fetch textual assessments through the official API."""
        try:
            return await self.hass.async_add_executor_job(self._get_text_grades, student)
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed("EDUPAGE error updating text assessments") from e

    async def get_subjects(self):
        try:
            return await self.hass.async_add_executor_job(self.api.get_subjects)
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(f"EDUPAGE error updating get_subjects() data from API: {e}")

    async def get_notifications(self):
        try:
            notifications = await self.hass.async_add_executor_job(
                self.api.get_notifications
            )
            _LOGGER.debug("EDUPAGE Notifications found %s", notifications)
            return notifications
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(
                f"EDUPAGE error updating get_notifications() data from API: {e}"
            )

    async def get_students(self):
        try:
            return await self.hass.async_add_executor_job(self.api.get_students)
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(
                f"EDUPAGE error updating get_students() data from API: {e}"
            )

    async def get_user_id(self):
        try:
            return await self.hass.async_add_executor_job(self.api.get_user_id)
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(
                f"EDUPAGE error updating get_user_id() data from API: {e}"
            )

    @staticmethod
    def _server_child_ids_from_page(page: str):
        """Return every child id the /user page names as the active child."""
        child_ids = set()
        for token in re.findall(r'"loggedChild"\s*:\s*([^,}\s]+)', page):
            if token in ("true", "false", "null"):
                raise ValueError("invalid server child identifier")
            if token.startswith('"') and token.endswith('"'):
                token = token[1:-1]
            if not re.fullmatch(r"-?\d+", token):
                raise ValueError("invalid server child identifier")
            child_ids.add(int(token))
        return child_ids

    def _select_student_context(self, student_id, subdomain, *, direct_student_only=False):
        """Select and verify the configured student using SDK/server evidence.

        Setup and refresh enable ``verify_server_marker``.
        The wrapper then reads ``/user`` itself and verifies the raw-page child
        marker from the same response whose data is adopted. This verifies
        selection at readback, not subsequent requests made in that context.
        Writes require the verified direct-student path instead.
        """
        verify_server_marker = getattr(self, "verify_server_marker", False)
        try:
            children = self.api.get_children()
        except (BadCredentialsException, IndexError) as exc:
            raise EdupageSessionExpired(
                "EduPage session expired while resolving the selected child"
            ) from exc
        except NotParentException:
            try:
                students = self.api.get_students() or []
                matching_students = [
                    student
                    for student in students
                    if str(student.person_id) == str(student_id)
                ]
                if len(matching_students) != 1:
                    raise EdupageChildContextError(
                        "Unable to establish the configured EduPage student context"
                    )

                student = matching_students[0]
                user_id = self.api.get_user_id()
                accepted_user_ids = {student.get_id()}
                student.set_student_only(True)
                try:
                    accepted_user_ids.add(student.get_id())
                finally:
                    student.set_student_only(False)
                if (
                    not isinstance(user_id, str)
                    or user_id not in accepted_user_ids
                    or str(self.api.subdomain).casefold() != str(subdomain).casefold()
                ):
                    raise EdupageChildContextError(
                        "Unable to establish the configured EduPage student context"
                    )
                self.grades_attributable = True
                return student
            except (BadCredentialsException, IndexError) as exc:
                raise EdupageSessionExpired(
                    "EduPage session expired while verifying the student account"
                ) from exc
            except EdupageChildContextError:
                raise
            except Exception as exc:  # noqa: BLE001
                raise EdupageChildContextError(
                    "Unable to establish the configured EduPage student context"
                ) from exc
        except Exception as exc:  # noqa: BLE001
            raise EdupageChildContextError(
                "Unable to establish the configured EduPage child context"
            ) from exc

        if direct_student_only:
            # Even verified parent selection cannot bind cached meals or the
            # message author to that child. Do not switch or dispatch a write.
            raise EdupageChildContextError("EduPage parent writes are disabled")

        if children:
            matching_children = [
                child
                for child in children
                if str(child.person_id) == str(student_id)
                and str(child.subdomain).casefold() == str(subdomain).casefold()
            ]
            if len(matching_children) != 1:
                raise EdupageChildContextError(
                    "Unable to establish the configured EduPage child context"
                )
            switch_target = matching_children[0]
            child_id = switch_target.person_id
        else:
            # EduPage can return a valid logged-in MyAccount page whose school
            # box has no child circles (observed during school holidays), so
            # get_children() returns []. switch_to_child() also accepts a numeric
            # student id on the current school; every server-side check below
            # still applies before any data is adopted.
            if isinstance(student_id, bool) or not (
                isinstance(student_id, int)
                or (
                    isinstance(student_id, str)
                    and student_id.isascii()
                    and student_id.isdigit()
                )
            ):
                raise EdupageChildContextError(
                    "Unable to establish the configured EduPage child context"
                )
            child_id = int(student_id)
            _LOGGER.debug(
                "EDUPAGE MyAccount child roster is empty for %s; "
                "trying direct child selection",
                subdomain,
            )
            switch_target = child_id

        try:
            self.api.switch_to_child(switch_target)
        except (BadCredentialsException, IndexError) as exc:
            raise EdupageSessionExpired(
                "EduPage session expired while switching to the selected child"
            ) from exc
        except Exception as exc:  # noqa: BLE001
            raise EdupageChildContextError(
                "Unable to switch to the configured EduPage child"
            ) from exc

        try:
            if verify_server_marker:
                user_response = self.api.session.get(
                    f"https://{self.api.subdomain}.edupage.org/user"
                )
                user_response.raise_for_status()
                user_page = user_response.text
                try:
                    # A login page (or any response without userhome data)
                    # means the stored session expired at this exact request.
                    LoginSession(self.api).parse_login_data(user_page)
                except (BadCredentialsException, IndexError) as exc:
                    raise EdupageSessionExpired(
                        "EduPage session expired while verifying the child context"
                    ) from exc

                server_child_ids = self._server_child_ids_from_page(user_page)
                if not server_child_ids:
                    raise ValueError("missing server child identifier")
                if server_child_ids != {child_id}:
                    raise ValueError("EduPage selected a different child context")

            else:
                server_child_id = (self.api.data or {}).get("loggedChild")
                if isinstance(server_child_id, bool) or not isinstance(
                    server_child_id, (int, str)
                ):
                    raise ValueError("invalid server child identifier")
                server_child_id = int(server_child_id)
                if server_child_id != child_id:
                    raise ValueError("EduPage selected a different child context")

            if (
                self.api._selected_child_id != child_id
                or str(self.api.subdomain).casefold() != str(subdomain).casefold()
            ):
                raise ValueError("EduPage selected a different child context")

            students = self.api.get_students() or []
            matching_students = [
                student
                for student in students
                if str(student.person_id) == str(child_id)
            ]
            if len(matching_students) != 1:
                raise ValueError("selected child is absent from the school data")
            # Grade responses carry no child identity. On parent accounts a
            # verified /user selection cannot prove which child a later grade
            # response belongs to, so grade-derived sections stay unavailable.
            self.grades_attributable = False
            return matching_students[0]
        except EdupageSessionExpired:
            raise
        except EdupageChildContextError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise EdupageChildContextError(
                "Unable to verify the configured EduPage child context"
            ) from exc

    async def get_classrooms(self):
        try:
            return await self.hass.async_add_executor_job(self.api.get_classrooms)
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(
                f"EDUPAGE error updating get_classrooms data from API: {e}"
            )

    async def get_teachers(self):
        try:
            return await self.hass.async_add_executor_job(self.api.get_teachers)
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(
                f"EDUPAGE error updating get_teachers data from API: {e}"
            )

    def _get_timetable(self, edu_student, day):
        """Get a timetable for the already selected and verified child."""
        try:
            return self.api.get_timetable(edu_student, day)
        except InsufficientPermissionsException:
            _LOGGER.debug(
                "EDUPAGE direct timetable access was rejected for %s; "
                "retrying through the selected child context",
                day,
            )
            return self.api.get_my_timetable(day)

    async def get_timetable(self, edu_student, day):
        try:
            timetable = await self.hass.async_add_executor_job(
                self._get_timetable, edu_student, day
            )
            if timetable is None:
                _LOGGER.debug("EDUPAGE timetable is None for %s", day)
            else:
                _LOGGER.debug("EDUPAGE timetable_data for %s: %s", day, timetable)
            return timetable
        except Exception as e:  # noqa: BLE001
            _LOGGER.error(
                "EDUPAGE error updating get_timetable() data for %s: %s", day, e
            )
            raise UpdateFailed(
                f"EDUPAGE error updating get_timetable() data for {day}: {e}"
            )

    def _fetch_meals_day(self, day):
        """Fallback canteen parser for schools whose canteen data is keyed
        under a different name than the school subdomain (e.g. a canteen
        shared by several schools). Only use a menu when exactly one entry
        has both a boarder id (``stravnikid``) and data for the requested day.
        """
        subdomain = self.api.subdomain
        url = f"https://{subdomain}.edupage.org/menu/?date={day.strftime('%Y%m%d')}"
        response = self.api.session.get(url).content.decode()
        _, marker, payload = response.partition("edupageData:")
        if not marker:
            raise InvalidMealsData("Missing canteen data in fallback response")
        lunch_data, _ = json.JSONDecoder().raw_decode(payload.lstrip())
        if not isinstance(lunch_data, dict):
            raise InvalidMealsData("Invalid canteen data in fallback response")

        day_key = day.strftime("%Y-%m-%d")
        registered_canteen_found = False
        candidates = []
        for value in lunch_data.values():
            if not isinstance(value, dict):
                continue
            listok = value.get("novyListok")
            if not isinstance(listok, dict):
                continue
            info = listok.get("addInfo")
            if not isinstance(info, dict) or not (candidate_id := info.get("stravnikid")):
                continue
            candidate_meals = listok.get(day_key)
            if candidate_meals is not None and not isinstance(candidate_meals, dict):
                continue
            registered_canteen_found = True
            if candidate_meals:
                candidates.append((candidate_id, candidate_meals))

        if not registered_canteen_found:
            raise InvalidMealsData("No canteen entry with a boarder id and valid menu data")
        if not candidates:
            return None
        if len(candidates) > 1:
            raise InvalidMealsData("Multiple canteen entries match the requested day")

        boarder_id, meals = candidates[0]
        parser = Lunches(self.api)
        try:
            return Meals(
                parser.parse_meal("1", meals.get("1"), boarder_id, day),
                parser.parse_meal("2", meals.get("2"), boarder_id, day),
                parser.parse_meal("3", meals.get("3"), boarder_id, day),
            )
        except (IndexError, AttributeError) as exc:
            raise InvalidMealsData("Could not parse the fallback canteen menu") from exc

    def _get_meals(self, day):
        try:
            return self.api.get_meals(day)
        except InvalidMealsData:
            # "Missing boarder id": the canteen is not stored under the
            # school subdomain; try the entry that holds the menu.
            return self._fetch_meals_day(day)

    async def get_meals(self, day):
        try:
            return await self.hass.async_add_executor_job(self._get_meals, day)
        except (IndexError, AttributeError) as e:
            _LOGGER.debug(
                "EDUPAGE get_meals returned empty or unsupported data for %s: %s",
                day,
                e,
            )
            return None
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(
                f"EDUPAGE error updating get_meals() data for {day}: {e}"
            ) from e

    async def get_timetable_changes(self, day):
        try:
            return await self.hass.async_add_executor_job(
                self.api.get_timetable_changes, day
            )
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(
                f"EDUPAGE error updating get_timetable_changes() data for {day}: {e}"
            )

    async def get_missing_teachers(self, day):
        try:
            result = await self.hass.async_add_executor_job(
                self.api.get_missing_teachers, day
            )
            return result or []
        except IndexError:
            _LOGGER.debug(
                "EDUPAGE get_missing_teachers returned invalid/empty data for %s",
                day,
            )
            return []
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(
                f"EDUPAGE error updating get_missing_teachers() data for {day}: {e}"
            ) from e

    async def get_next_ringing_time(self, day_time):
        try:
            return await self.hass.async_add_executor_job(
                self.api.get_next_ringing_time, day_time
            )
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(
                f"EDUPAGE error updating get_next_ringing_time() data from API: {e}"
            )

    async def get_school_year(self) -> int:
        """Returns the current school year."""
        try:
            return await self.hass.async_add_executor_job(self.api.get_school_year)
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(
                f"EDUPAGE error updating get_school_year() data from API: {e}"
            )

    async def get_grades_for_term(self, year: int, term):
        """Returns grades for a specific school term."""
        try:
            return await self.hass.async_add_executor_job(
                self.api.get_grades_for_term, year, term
            )
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(
                f"EDUPAGE error updating get_grades_for_term() data from API: {e}"
            )

    # ------------------------------------------------------------------
    # Action methods used by services
    # ------------------------------------------------------------------

    async def choose_meal(self, meal, number: int):
        try:
            await self.hass.async_add_executor_job(meal.choose, self.api, number)
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(f"EDUPAGE error choosing meal: {e}")

    async def sign_off_meal(self, meal):
        try:
            await self.hass.async_add_executor_job(meal.sign_off, self.api)
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(f"EDUPAGE error signing off meal: {e}")

    async def rate_meal(self, rating, quantity: int, quality: int):
        try:
            await self.hass.async_add_executor_job(
                rating.rate, self.api, quantity, quality
            )
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(f"EDUPAGE error rating meal: {e}")

    async def resolve_recipients(self, recipients):
        """Resolve recipient strings to EduPage account objects.

        ``edupage-api``'s ``send_message`` expects account objects (or their
        ``get_id()`` strings like ``s123``/``u456``). A free-text name would be
        sent verbatim as ``selectedUser`` and fail against EduPage. We therefore
        match each recipient against the known students and teachers (by numeric
        ``person_id`` or by case-insensitive name) and raise if one cannot be
        resolved.
        """
        names = []
        ids = []
        for raw in recipients:
            raw = str(raw).strip()
            if not raw:
                continue
            if raw.isdigit():
                ids.append(raw)
            else:
                names.append(raw)
        if not names and not ids:
            raise UpdateFailed("EduPage send_message: no recipients given")

        resolved = []
        unmatched = list(names)
        for account_list in (await self.get_students(), await self.get_teachers()):
            for account in account_list or []:
                needle = str(account.person_id)
                if needle in ids:
                    resolved.append(account)
                    ids.remove(needle)
                elif account.name and account.name.lower() in [n.lower() for n in unmatched]:
                    resolved.append(account)
                    matched_name = next(n for n in unmatched if n.lower() == account.name.lower())
                    unmatched.remove(matched_name)

        if ids:
            raise UpdateFailed(
                f"EduPage send_message: could not resolve recipient id(s): {', '.join(ids)}"
            )
        if unmatched:
            raise UpdateFailed(
                f"EduPage send_message: could not resolve recipient(s): {', '.join(unmatched)}"
            )
        return resolved

    async def send_message(self, recipients, body: str):
        try:
            accounts = await self.resolve_recipients(recipients)
            # edupage-api sends the first ``selectedUser`` using the exact
            # ``EduAccount`` type check; student/teacher subclasses are not
            # accepted and would be string-joined, so we pass the resolved
            # recipient IDs (e.g. ``s123``/``u456``) instead of the objects.
            recipient_ids = [account.get_id() for account in accounts]
            return await self.hass.async_add_executor_job(
                self.api.send_message, recipient_ids, body
            )
        except UpdateFailed:
            raise
        except Exception as e:  # noqa: BLE001
            raise UpdateFailed(f"EDUPAGE error sending message: {e}")
