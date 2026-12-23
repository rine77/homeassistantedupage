import logging
import asyncio
import hashlib
from datetime import datetime, timedelta
from functools import partial

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_USERNAME
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
import voluptuous as vol
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .homeassistant_edupage import Edupage, EdupageSessionExpired
from .entity_helpers import student_device_info
from edupage_api.lunches import MealType
from edupage_api.grades import Term
from .const import (
    DOMAIN,
    CONF_EXPERIMENTAL_HOMEWORK_SOURCE,
    CONF_FETCH_CANTEEN,
    CONF_PHPSESSID,
    CONF_STUDENT_ID,
    CONF_STUDENT_NAME,
    CONF_SUBDOMAIN,
    CONF_TIMETABLE_DAYS,
    DEFAULT_EXPERIMENTAL_HOMEWORK_SOURCE,
    DEFAULT_FETCH_CANTEEN,
    DEFAULT_TIMETABLE_DAYS,
    MAX_TIMETABLE_DAYS,
    MIN_TIMETABLE_DAYS,
)
from .field_test_assignments import (
    EXPERIMENTAL_HOMEWORK_ENABLED_KEY,
    EXPERIMENTAL_HOMEWORK_KEY,
    normalize_field_test_assignments,
)

_LOGGER = logging.getLogger("custom_components.homeassistant_edupage")

async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the integration (config-entry only)."""
    _LOGGER.debug("INIT called async_setup")
    return True


def _class_ids_match(first, second) -> bool:
    """Return whether two EduPage class IDs identify the same class.

    Some endpoints expose the same numeric class ID with a different sign.
    Preserve exact comparison for non-numeric identifiers.
    """
    try:
        return abs(int(first)) == abs(int(second))
    except (TypeError, ValueError):
        return str(first) == str(second)


def _account_key(username: str) -> str:
    """Stable identity of one EduPage login.

    The key must survive a session-cookie rotation and a school switch: both
    keep the same login while changing the cookie (and a school switch even
    changes the subdomain the session talks to). Keying on either would split
    one server-side session into several lock domains.
    """
    return str(username).casefold()


def _session_context_lock(hass: HomeAssistant, key: str) -> asyncio.Lock:
    """Share one in-process context lock across entries of the same account."""
    lock_key = hashlib.sha256(key.encode("utf-8")).hexdigest()
    locks = hass.data.setdefault(f"_{DOMAIN}_session_context_locks", {})
    return locks.setdefault(lock_key, asyncio.Lock())


def _consume_background_operation(task: asyncio.Task) -> None:
    """Retrieve and minimally report errors after a caller was cancelled."""
    if task.cancelled():
        return
    if (error := task.exception()) is not None:
        _LOGGER.warning(
            "EDUPAGE session operation failed after cancellation: %s",
            type(error).__name__,
        )


async def _run_session_context_operation(lock, operation):
    """Run an operation while retaining its session lock through completion."""
    async with lock:
        return await operation()


async def _start_session_context_operation(lock, operation, on_cancel=None):
    """Shield a locked session operation from caller cancellation.

    The caller still receives cancellation promptly, but the detached operation
    keeps the shared lock until any running SDK executor work has completed.
    """
    operation_task = asyncio.create_task(
        _run_session_context_operation(lock, operation)
    )
    try:
        return await asyncio.shield(operation_task)
    except asyncio.CancelledError:
        if on_cancel is not None:
            on_cancel()
        operation_task.add_done_callback(_consume_background_operation)
        raise


async def _select_verified_student_context(hass, edupage, student_id, subdomain):
    """Verify the server's /user marker while holding the session lock."""
    previous_verification = getattr(edupage, "verify_server_marker", False)
    edupage.verify_server_marker = True
    try:
        return await hass.async_add_executor_job(
            edupage._select_student_context, student_id, subdomain
        )
    finally:
        edupage.verify_server_marker = previous_verification


async def _require_direct_student_for_write(hass: HomeAssistant, coordinator) -> None:
    """Require fresh direct-student identity under the service's session lock.

    The session cookie may have been rotated by another entry since this
    coordinator last refreshed, so the client is reloaded with the currently
    stored id before verifying the student and school.
    """
    entry = getattr(coordinator, "config_entry", None)
    session_id = (entry.data or {}).get(CONF_PHPSESSID) if entry is not None else None
    message = (
        "EduPage write services require a verified direct student account. "
        "Parent and unverified accounts cannot use them."
    )
    if not session_id:
        raise ServiceValidationError(message)
    try:
        await coordinator.edupage.login(
            coordinator.username, coordinator.subdomain, session_id
        )
        await hass.async_add_executor_job(
            partial(
                coordinator.edupage._select_student_context,
                coordinator.student_id,
                coordinator.subdomain,
                direct_student_only=True,
            )
        )
    except EdupageSessionExpired:
        raise  # Keep the existing, actionable re-authentication error.
    except UpdateFailed as exc:
        raise ServiceValidationError(message) from exc


def _option_timetable_days(value) -> int:
    """Return a safe timetable horizon for option or direct input."""
    try:
        days = int(value)
    except (TypeError, ValueError):
        return DEFAULT_TIMETABLE_DAYS
    return max(MIN_TIMETABLE_DAYS, min(MAX_TIMETABLE_DAYS, days))


async def _collect_data(
    edupage,
    student,
    student_name,
    *,
    timetable_days=DEFAULT_TIMETABLE_DAYS,
    fetch_canteen=DEFAULT_FETCH_CANTEEN,
    experimental_homework_source=DEFAULT_EXPERIMENTAL_HOMEWORK_SOURCE,
):
    """Gather all EduPage data sections for a student.

    Each optional data source is fetched independently. A failure in one
    source (e.g. a ``get_grades()`` crash) must not discard the rest of the
    data; the failed section falls back to an empty list so timetable,
    calendar, meals and substitution data are still returned.

    Per-section freshness is recorded in the returned ``data_ok`` mapping so
    sensors can tell whether their own source data was actually refreshed this
    poll (rather than inferring it from ``coordinator.last_update_success``,
    which stays ``True`` when only one section fails).
    """
    data_ok = {}
    grades_attributable = bool(getattr(edupage, "grades_attributable", True))
    student_data = {"id": student.person_id, "name": student_name}
    if (class_id := getattr(student, "class_id", None)) is not None:
        student_data["class_id"] = class_id
        try:
            classes = await edupage.get_classes()
            student_class = next(
                (
                    item
                    for item in classes or []
                    if _class_ids_match(
                        getattr(item, "class_id", None), class_id
                    )
                ),
                None,
            )
            if student_class is not None:
                student_data["class_names"] = list(
                    dict.fromkeys(
                        value
                        for value in (
                            getattr(student_class, "short", None),
                            getattr(student_class, "name", None),
                        )
                        if value
                    )
                )
        except Exception as e:  # noqa: BLE001
            _LOGGER.warning("get_classes failed: %s", e)

    if grades_attributable:
        try:
            grades = await edupage.get_grades()
            data_ok["grades"] = True
        except Exception as e:  # noqa: BLE001
            _LOGGER.warning("get_grades failed: %s", e)
            grades = []
            data_ok["grades"] = False
    else:
        grades = []
        data_ok["grades"] = False

    if grades_attributable:
        try:
            text_grades = await edupage.get_text_grades(student)
            data_ok["text_grades"] = True
        except Exception as e:  # noqa: BLE001
            # This optional source must not prevent other data from refreshing.
            _LOGGER.debug("get_text_grades failed (%s)", type(e).__name__)
            text_grades = []
            data_ok["text_grades"] = False
    else:
        text_grades = []
        data_ok["text_grades"] = False

    try:
        subjects = await edupage.get_subjects()
        data_ok["subjects"] = True
    except Exception as e:  # noqa: BLE001
        _LOGGER.warning("get_subjects failed: %s", e)
        subjects = []
        data_ok["subjects"] = False

    try:
        notifications = await edupage.get_notifications()
        data_ok["notifications"] = True
    except Exception as e:  # noqa: BLE001
        _LOGGER.warning("get_notifications failed: %s", e)
        notifications = []
        data_ok["notifications"] = False

    experimental_homework = []
    if experimental_homework_source:
        try:
            raw_homework = await edupage.get_homework()
            experimental_homework = normalize_field_test_assignments(
                raw_homework
            )
            data_ok[EXPERIMENTAL_HOMEWORK_KEY] = True
        except Exception as e:  # noqa: BLE001
            _LOGGER.warning(
                "get_homework failed (%s)", type(e).__name__
            )
            experimental_homework = []
            data_ok[EXPERIMENTAL_HOMEWORK_KEY] = False

    today = datetime.now().date()
    timetable_days = _option_timetable_days(timetable_days)

    timetable_data = {}
    timetable_data_canceled = {}
    timetable_ok = False
    for offset in range(timetable_days):
        current_date = today + timedelta(days=offset)
        try:
            timetable = await edupage.get_timetable(
                student, current_date
            )
        except Exception as e:  # noqa: BLE001
            _LOGGER.error(
                "Failed to fetch timetable data for %s: %s",
                current_date,
                e,
            )
            break
        timetable_ok = True
        lessons_to_add = []
        canceled_lessons = []
        if timetable is not None:
            for lesson in timetable:
                if not lesson.is_cancelled:
                    lessons_to_add.append(lesson)
                else:
                    canceled_lessons.append(lesson)
        if lessons_to_add:
            timetable_data[current_date] = lessons_to_add
        if canceled_lessons:
            timetable_data_canceled[current_date] = canceled_lessons
    data_ok["timetable"] = timetable_ok

    canteen_menu_data = {}
    canteen_ok = False
    if fetch_canteen:
        for offset in range(14):
            current_date = today + timedelta(days=offset)
            try:
                meals = await edupage.get_meals(current_date)
            except Exception as e:  # noqa: BLE001
                _LOGGER.warning(
                    "Failed to fetch meals data for %s: %s",
                    current_date,
                    e,
                )
                continue
            canteen_ok = True
            meals_to_add = []
            if meals is not None:
                for meal in (meals.snack, meals.lunch, meals.afternoon_snack):
                    if meal is not None and meal.menus:
                        meals_to_add.append(meal)
            if meals_to_add:
                canteen_menu_data[current_date] = meals_to_add
    data_ok["canteen_menu"] = canteen_ok

    # Substitution / ringing extras for sensors.
    try:
        timetable_changes = await edupage.get_timetable_changes(today)
        data_ok["timetable_changes"] = True
    except Exception as e:  # noqa: BLE001
        _LOGGER.warning(
            "get_timetable_changes failed for %s: %s", today, e
        )
        timetable_changes = []
        data_ok["timetable_changes"] = False

    try:
        missing_teachers = await edupage.get_missing_teachers(today)
        data_ok["missing_teachers"] = True
    except Exception as e:  # noqa: BLE001
        _LOGGER.warning(
            "get_missing_teachers failed for %s: %s", today, e
        )
        missing_teachers = []
        data_ok["missing_teachers"] = False

    try:
        next_ringing = await edupage.get_next_ringing_time(
            datetime.now()
        )
        data_ok["next_ringing"] = True
    except Exception as e:  # noqa: BLE001
        _LOGGER.warning("get_next_ringing_time failed: %s", e)
        next_ringing = None
        data_ok["next_ringing"] = False

    # Per-term grades for grade-average sensors.
    school_year = None
    grades_per_term = {}
    data_ok["grades_per_term"] = False
    if grades_attributable:
        try:
            school_year = await edupage.get_school_year()
            data_ok["school_year"] = school_year is not None
            term_map = {"first": Term.FIRST, "second": Term.SECOND}
            all_terms_ok = school_year is not None
            for term_key, term_enum in term_map.items():
                try:
                    grades_per_term[
                        term_key
                    ] = await edupage.get_grades_for_term(
                        school_year, term_enum
                    )
                except Exception as e:  # noqa: BLE001
                    _LOGGER.warning(
                        "get_grades_for_term(%s) failed: %s", term_key, e
                    )
                    grades_per_term[term_key] = []
                    all_terms_ok = False
            data_ok["grades_per_term"] = all_terms_ok
        except Exception as e:  # noqa: BLE001
            _LOGGER.warning("get_school_year failed: %s", e)
            school_year = None
            data_ok["school_year"] = False
    else:
        data_ok["school_year"] = False

    return {
        "student": student_data,
        "grades": grades,
        "grades_attributable": grades_attributable,
        "text_grades": text_grades,
        "subjects": subjects,
        "timetable": timetable_data,
        "canteen_menu": canteen_menu_data,
        "cancelled_lessons": timetable_data_canceled,
        "notifications": notifications,
        EXPERIMENTAL_HOMEWORK_ENABLED_KEY: bool(experimental_homework_source),
        EXPERIMENTAL_HOMEWORK_KEY: experimental_homework,
        "timetable_changes": timetable_changes,
        "missing_teachers": missing_teachers,
        "next_ringing": next_ringing,
        "school_year": school_year,
        "grades_per_term": grades_per_term,
        "data_ok": data_ok,
        "last_updated": datetime.now().isoformat(),
    }

def _store_session_id(
    hass: HomeAssistant, target: ConfigEntry, new_id: str, *, suppress: bool = True
) -> None:
    """Persist a rotated session id, optionally without reloading the entry.

    ``suppress`` records the exact expected state (new session id plus all
    other keys), so the listener only skips *this* change and never masks a
    later real configuration change.
    """
    if target.data.get(CONF_PHPSESSID) == new_id:
        # Nothing changed: do not leave a marker behind for a non-update.
        return
    loaded = hass.config_entries.async_get_entry(target.entry_id)
    if suppress and loaded is not None and loaded.state is ConfigEntryState.LOADED:
        # Only a loaded entry has a listener that can consume the marker. A
        # setup-time update (state SETUP_IN_PROGRESS) must not leave one.
        rest = {
            key: value
            for key, value in target.data.items()
            if key not in (CONF_PHPSESSID,)
        }
        hass.data.setdefault(f"_{DOMAIN}_suppress_reload", {})[target.entry_id] = {
            "session": new_id,
            "rest": rest,
            "options": dict(target.options),
        }
    hass.config_entries.async_update_entry(
        target, data={**target.data, CONF_PHPSESSID: new_id}
    )


async def _async_update_listener(
        hass: HomeAssistant,
        entry: ConfigEntry,
) -> None:
    """Reload the config entry when its options change."""
    suppressed = hass.data.get(f"_{DOMAIN}_suppress_reload") or {}
    current = hass.config_entries.async_get_entry(entry.entry_id)
    if current is None or current.state is not ConfigEntryState.LOADED:
        # The listener was scheduled before the entry was unloaded: it belongs
        # to a registration that no longer exists and must not start the entry.
        suppressed.pop(entry.entry_id, None)
        _LOGGER.debug("INIT entry no longer loaded; ignoring the update")
        return
    marker = suppressed.get(entry.entry_id)
    if marker is not None:
        # Only the recorded internal change is skipped. Anything else (or a
        # marker left over from a different change) reloads normally.
        del suppressed[entry.entry_id]
        rest = {
            key: value
            for key, value in entry.data.items()
            if key not in (CONF_PHPSESSID,)
        }
        if (
            marker["session"] == entry.data.get(CONF_PHPSESSID)
            and marker["rest"] == rest
            and marker.get("options") == dict(entry.options)
        ):
            _LOGGER.debug("INIT session update; skipping the reload")
            return
    await hass.config_entries.async_reload(entry.entry_id)


def _async_group_config_entry_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    student_id,
    student_name,
) -> None:
    """Attach all existing config-entry entities to the student's device.

    This explicitly migrates older and disabled entity-registry entries that
    are not instantiated during platform setup and therefore cannot acquire
    newly added ``device_info`` automatically.
    """
    if hass.config_entries.async_get_entry(entry.entry_id) is None:
        return

    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        **student_device_info(student_id, student_name),
    )
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(
        entity_registry, entry.entry_id
    ):
        if entity.device_id != device.id:
            entity_registry.async_update_entity(
                entity.entity_id, device_id=device.id
            )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up EduPage integration and validate the stored session."""
    if DOMAIN not in hass.data:
        hass.data[DOMAIN] = {}

    username = entry.data[CONF_USERNAME]
    subdomain = entry.data[CONF_SUBDOMAIN]
    phpsessid = entry.data[CONF_PHPSESSID]
    student_id = entry.data[CONF_STUDENT_ID]
    stored_student_name = entry.data.get(CONF_STUDENT_NAME)
    timetable_days = _option_timetable_days(
        entry.options.get(CONF_TIMETABLE_DAYS, DEFAULT_TIMETABLE_DAYS)
    )
    fetch_canteen = bool(
        entry.options.get(CONF_FETCH_CANTEEN, DEFAULT_FETCH_CANTEEN)
    )
    experimental_homework_source = bool(
        entry.options.get(
            CONF_EXPERIMENTAL_HOMEWORK_SOURCE,
            DEFAULT_EXPERIMENTAL_HOMEWORK_SOURCE,
        )
    )
    edupage = Edupage(hass=hass, sessionid=phpsessid)
    session_context_lock = _session_context_lock(hass, _account_key(username))
    coordinator = None

    async def persist_rotated_session(
        *, suppress_reload: bool = True
    ) -> str | None:
        """Store the cookie this client holds and pass it to sister entries.

        Only entries that provably used the same previous session - same
        previous id, same target host - are updated. An independent session is
        never merged into this one.
        """
        # Read the baseline now: a previous rotation inside the same refresh
        # has already moved the stored value to the next hop.
        stored = entry.data.get(CONF_PHPSESSID) or phpsessid
        current_id = await hass.async_add_executor_job(
            edupage.current_session_id, subdomain, stored
        )
        if not current_id or current_id == stored:
            return current_id
        _LOGGER.debug("EDUPAGE session id rotated; storing the new session id")
        _store_session_id(hass, entry, current_id, suppress=suppress_reload)
        for other in hass.config_entries.async_entries(DOMAIN):
            if other.entry_id == entry.entry_id:
                continue
            if other.data.get(CONF_SUBDOMAIN) != subdomain:
                continue
            if other.data.get(CONF_PHPSESSID) != stored:
                continue
            # A sibling may already be loaded and running: hand it the cookie
            # without restarting it.
            _store_session_id(hass, other, current_id, suppress=True)
        return current_id

    try:
        # Session reload and every scoped read share a lock with sibling entries.
        async def initial_login():
            # Read under the lock: another entry may have stored a rotated id
            # while we were waiting for it.
            current = entry.data.get(CONF_PHPSESSID) or phpsessid
            await edupage.login(username, subdomain, current)
            # The update listener is not registered yet during setup, so no
            # suppression marker is set here.
            await persist_rotated_session(suppress_reload=False)

        await _start_session_context_operation(session_context_lock, initial_login)
        _LOGGER.debug("INIT login_success (session reloaded)")
    except EdupageSessionExpired as e:
        _LOGGER.error("INIT stored session invalid/expired: %s", e)
        entry.async_start_reauth(
            hass, context={"title_placeholders": {"name": entry.title}}
        )
        return False
    except Exception as e:  # noqa: BLE001
        _LOGGER.error("INIT session load failed: %s", e)
        return False

    fetch_lock = asyncio.Lock()

    async def fetch_in_session_context(cancelled: asyncio.Event):
        """Collect data unless this particular update was abandoned.

        The cancellation marker belongs to one update only. A permanent marker
        would disable every later update of the same entry.
        """
        if cancelled.is_set():
            return None

        try:
            # The stored id may have been updated by an earlier refresh.
            session_id = entry.data.get(CONF_PHPSESSID) or phpsessid
            await edupage.login(username, subdomain, session_id)
            # Checked before *and* after the context work: switch_to_child and
            # switch_to_school may rotate the cookie themselves.
            await persist_rotated_session()
            if cancelled.is_set():
                return None
            student = await _select_verified_student_context(
                hass, edupage, student_id, subdomain
            )
            # A rotation confirmed by the context call is stored even if the
            # caller was cancelled meanwhile - nothing is published either way.
            await persist_rotated_session()
            if cancelled.is_set():
                return None
            student_name = (
                student.name
                or stored_student_name
                or str(student.person_id)
            )
            data = await _collect_data(
                edupage,
                student,
                student_name,
                timetable_days=timetable_days,
                fetch_canteen=fetch_canteen,
                experimental_homework_source=experimental_homework_source,
            )
            await persist_rotated_session()
            return data

        except EdupageSessionExpired as e:
            if cancelled.is_set():
                return None
            _LOGGER.error("INIT session expired during update: %s", e)
            entry.async_start_reauth(
                hass, context={"title_placeholders": {"name": entry.title}}
            )
            raise UpdateFailed("EduPage session expired") from e
        except Exception as e:
            if cancelled.is_set():
                return None
            _LOGGER.error("INIT Failed: %s", e)
            if isinstance(e, UpdateFailed):
                raise
            raise UpdateFailed("EduPage update failed") from e

    async def fetch_data():
        """Fetch all integration data in the verified student's context."""
        _LOGGER.debug("INIT called fetch_data")

        async with fetch_lock:
            cancelled = asyncio.Event()

            async def operation():
                return await fetch_in_session_context(cancelled)

            return await _start_session_context_operation(
                session_context_lock,
                operation,
                on_cancel=cancelled.set,
            )

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name="Edupage",
        update_method=fetch_data,
        update_interval=timedelta(minutes=30),
        config_entry=entry,
    )
    coordinator.edupage = edupage
    coordinator.fetch_lock = fetch_lock
    setattr(coordinator, "session_context_lock", session_context_lock)
    setattr(coordinator, "student_id", student_id)
    setattr(coordinator, "username", username)
    setattr(coordinator, "subdomain", subdomain)
    setattr(coordinator, "timetable_days", timetable_days)
    setattr(coordinator, "fetch_canteen", fetch_canteen)
    setattr(
        coordinator,
        "experimental_homework_source",
        experimental_homework_source,
    )

    try:
        hass.data[DOMAIN][entry.entry_id] = coordinator
        await coordinator.async_config_entry_first_refresh()
        _LOGGER.debug("INIT Coordinator successfully initialized")
    except Exception as e:  # noqa: BLE001
        _LOGGER.error("INIT Error during async_setup_entry: %s", e)
        if entry.entry_id in hass.data[DOMAIN]:
            del hass.data[DOMAIN][entry.entry_id]
        return False

    current_student = coordinator.data.get("student", {}) if coordinator.data else {}
    _async_group_config_entry_entities(
        hass,
        entry,
        current_student.get("id", student_id),
        current_student.get("name") or stored_student_name or str(student_id),
    )

    await hass.config_entries.async_forward_entry_setups(
        entry, ["calendar", "sensor", "event", "todo"]
    )
    _LOGGER.debug("INIT forwarded")

    await _setup_services(hass)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    return True

# ---------------------------------------------------------------------------
# Services
# ---------------------------------------------------------------------------

MEAL_TYPES = {
    "snack": MealType.SNACK,
    "lunch": MealType.LUNCH,
    "afternoon_snack": MealType.AFTERNOON_SNACK,
}

_services_ready = False


def _resolve_coordinator(hass, call: ServiceCall):
    """Resolve the coordinator targeted by a service call.

    Services are registered ONCE globally (not per config entry) so that
    multiple student/account entries no longer overwrite each other's handlers.
    The optional ``entry_id`` in the call data selects a specific entry;
    otherwise the current (usually single) entry is used. An ``entry_id`` that
    is supplied but not loaded always raises rather than falling back to
    another account.
    """
    entries = hass.data.get(DOMAIN, {})
    entry_id = (call.data or {}).get("entry_id")
    if entry_id and entry_id in entries:
        return entries[entry_id]
    if entry_id and entry_id not in entries:
        raise vol.Invalid(f"EduPage entry_id {entry_id} is not loaded")
    if not entries:
        raise vol.Invalid("No EduPage config entry is loaded")
    if len(entries) > 1 and not entry_id:
        raise vol.Invalid(
            "Multiple EduPage entries are loaded; specify 'entry_id' to choose one"
        )
    return next(iter(entries.values()))


def _find_meal(coordinator, meal_date: str, meal_type: str):
    """Locate a Meal object from the coordinator's cached canteen data."""
    try:
        day = datetime.strptime(meal_date, "%Y-%m-%d").date()
    except (TypeError, ValueError) as e:
        raise vol.Invalid("Invalid date, expected YYYY-MM-DD") from e

    meal_type_enum = MEAL_TYPES.get(meal_type.lower())
    if meal_type_enum is None:
        raise vol.Invalid(
            f"Invalid meal_type, expected one of {', '.join(MEAL_TYPES)}"
        )

    day_meals = coordinator.data.get("canteen_menu", {}).get(day, [])
    for meal in day_meals:
        if meal.meal_type == meal_type_enum:
            return meal
    raise vol.Invalid(
        f"No {meal_type} meal found in the canteen data for {meal_date}"
    )


def _find_menu(meal, menu_number):
    """Locate a Menu (by number) inside a Meal for rating purposes."""
    for menu in meal.menus or []:
        if menu.number == str(menu_number):
            return menu
    raise vol.Invalid(f"Menu number {menu_number} not found for the given meal")


async def _setup_services(hass: HomeAssistant):
    """Register EduPage services once, globally.

    Registration happens a single time (guarded) so that loading a second
    config entry cannot replace the handlers of the first. Each service call
    resolves its target coordinator from the optional ``entry_id``.
    """
    global _services_ready
    if _services_ready:
        return
    _services_ready = True

    async def async_choose_meal(call: ServiceCall):
        coordinator = _resolve_coordinator(hass, call)
        number = call.data.get("number")
        operation_cancelled = asyncio.Event()

        async def choose_in_context():
            if operation_cancelled.is_set():
                return
            await _require_direct_student_for_write(hass, coordinator)
            if operation_cancelled.is_set():
                return
            meal = _find_meal(coordinator, call.data.get("date"), call.data.get("meal_type"))
            await coordinator.edupage.choose_meal(meal, number)

        async with coordinator.fetch_lock:
            await _start_session_context_operation(
                coordinator.session_context_lock,
                choose_in_context,
                on_cancel=operation_cancelled.set,
            )
        await coordinator.async_request_refresh()

    async def async_sign_off_meal(call: ServiceCall):
        coordinator = _resolve_coordinator(hass, call)
        operation_cancelled = asyncio.Event()

        async def sign_off_in_context():
            if operation_cancelled.is_set():
                return
            await _require_direct_student_for_write(hass, coordinator)
            if operation_cancelled.is_set():
                return
            meal = _find_meal(coordinator, call.data.get("date"), call.data.get("meal_type"))
            await coordinator.edupage.sign_off_meal(meal)

        async with coordinator.fetch_lock:
            await _start_session_context_operation(
                coordinator.session_context_lock,
                sign_off_in_context,
                on_cancel=operation_cancelled.set,
            )
        await coordinator.async_request_refresh()

    async def async_rate_meal(call: ServiceCall):
        coordinator = _resolve_coordinator(hass, call)
        quantity = call.data.get("quantity")
        quality = call.data.get("quality")
        operation_cancelled = asyncio.Event()

        async def rate_in_context():
            if operation_cancelled.is_set():
                return
            await _require_direct_student_for_write(hass, coordinator)
            if operation_cancelled.is_set():
                return
            meal = _find_meal(coordinator, call.data.get("date"), call.data.get("meal_type"))
            menu = _find_menu(meal, call.data.get("menu_number"))
            if menu.rating is None:
                raise vol.Invalid(
                    "This menu has no rating object; it may not be rateable yet"
                )
            await coordinator.edupage.rate_meal(menu.rating, quantity, quality)

        async with coordinator.fetch_lock:
            await _start_session_context_operation(
                coordinator.session_context_lock,
                rate_in_context,
                on_cancel=operation_cancelled.set,
            )
        await coordinator.async_request_refresh()

    async def async_send_message(call: ServiceCall):
        coordinator = _resolve_coordinator(hass, call)
        recipients_raw = call.data.get("recipients")
        body = call.data.get("body")
        if isinstance(recipients_raw, str):
            recipients_raw = [r.strip() for r in recipients_raw.split(",") if r.strip()]
        if not recipients_raw:
            raise vol.Invalid("At least one recipient is required")
        operation_cancelled = asyncio.Event()

        async def send_message_in_context():
            if operation_cancelled.is_set():
                return
            await _require_direct_student_for_write(hass, coordinator)
            if operation_cancelled.is_set():
                return
            await coordinator.edupage.send_message(recipients_raw, body)

        async with coordinator.fetch_lock:
            await _start_session_context_operation(
                coordinator.session_context_lock,
                send_message_in_context,
                on_cancel=operation_cancelled.set,
            )

    entry_opt = {vol.Optional("entry_id"): cv.string}

    hass.services.async_register(
        DOMAIN,
        "choose_meal",
        async_choose_meal,
        vol.Schema(
            {
                **entry_opt,
                vol.Required("date"): cv.string,
                vol.Required("meal_type"): vol.In(list(MEAL_TYPES)),
                vol.Required("number"): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=8)
                ),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "sign_off_meal",
        async_sign_off_meal,
        vol.Schema(
            {
                **entry_opt,
                vol.Required("date"): cv.string,
                vol.Required("meal_type"): vol.In(list(MEAL_TYPES)),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "rate_meal",
        async_rate_meal,
        vol.Schema(
            {
                **entry_opt,
                vol.Required("date"): cv.string,
                vol.Required("meal_type"): vol.In(list(MEAL_TYPES)),
                vol.Required("menu_number"): cv.string,
                vol.Required("quantity"): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=10)
                ),
                vol.Required("quality"): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=10)
                ),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "send_message",
        async_send_message,
        vol.Schema(
            {
                **entry_opt,
                vol.Required("recipients"): cv.ensure_list,
                vol.Required("body"): cv.string,
            }
        ),
    )


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload ConfigEntry."""
    _LOGGER.debug("INIT called async_unload_entry")

    unload_results = await asyncio.gather(
        *(
            hass.config_entries.async_forward_entry_unload(entry, platform)
            for platform in ("calendar", "sensor", "event", "todo")
        )
    )
    unload_ok = all(unload_results)

    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        suppressed = hass.data.get(f"_{DOMAIN}_suppress_reload")
        if suppressed is not None:
            suppressed.pop(entry.entry_id, None)


    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Invalidate the EduPage session when the account is deleted.

    The stored PHPSESSID is dead once the entry is gone, so log out on the
    server rather than leaving it valid until it expires on its own.

    Skipped when another entry still holds the same PHPSESSID - two students on
    one EduPage account share a session, and invalidating it here would break
    the sibling entry. Failures are logged and swallowed: the entry is being
    deleted either way, and an orphaned session is not worth blocking removal
    for.
    """
    phpsessid = entry.data.get(CONF_PHPSESSID)
    if not phpsessid:
        return

    account_key = _account_key(entry.data[CONF_USERNAME])

    def _siblings() -> list:
        """Entries that share this login.

        Compared by account, not by cookie: after a rotation two entries of the
        same login can hold different cookie values and still share one
        server-side session.
        """
        # Conservative on purpose: any remaining entry of the same login may
        # still use this server session. Whether two different cookie values
        # belong to one session is not provable here, and a wrong logout breaks
        # the surviving entry, so the session is left to expire instead.
        return [
            other
            for other in hass.config_entries.async_entries(DOMAIN)
            if other.entry_id != entry.entry_id
            and _account_key(other.data.get(CONF_USERNAME, "")) == account_key
        ]

    # Fast path: nothing to invalidate while another entry still uses it.
    if _siblings():
        _LOGGER.debug(
            "INIT keeping the EduPage session; other entries still use it"
        )
        return

    edupage = Edupage(hass=hass, sessionid=phpsessid)
    lock = _session_context_lock(
        hass,
        _account_key(entry.data[CONF_USERNAME]),
    )

    async def invalidate() -> None:
        # Re-check inside the lock: a sibling entry may have appeared or the
        # remaining entry may be the only user of this session.
        siblings = _siblings()
        if siblings:
            _LOGGER.debug(
                "INIT keeping the EduPage session; %s other entr%s still uses it",
                len(siblings),
                "y" if len(siblings) == 1 else "ies",
            )
            return
        await edupage.login(
            entry.data[CONF_USERNAME], entry.data[CONF_SUBDOMAIN], phpsessid
        )
        await edupage.logout()

    try:
        # Login and logout must not interleave with a running refresh or a
        # service call that still uses this session.
        await _start_session_context_operation(lock, invalidate)
        _LOGGER.debug("INIT EduPage session invalidated on entry removal")
    except Exception as e:  # noqa: BLE001
        _LOGGER.debug("INIT could not invalidate the EduPage session: %s", e)
