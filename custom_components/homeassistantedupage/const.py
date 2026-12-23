"""Constants for the EduPage Schooling System component."""

# Component domain, used to store component data in hass data.
DOMAIN = "homeassistantedupage"
CONF_SUBDOMAIN = "subdomain"
CONF_PHPSESSID = "PHPSESSID"
CONF_STUDENT_ID = "student_id"
CONF_STUDENT_NAME = "student_name"
CONF_TWO_FACTOR_CODE = "two_factor_code"
CONF_SUBJECT_IDS = "subject_ids"
CONF_NO_SUBJECT_SENSORS = "no_subject_sensors"
CONF_TIMETABLE_DAYS = "timetable_days"
CONF_FETCH_CANTEEN = "fetch_canteen"
CONF_EXPERIMENTAL_HOMEWORK_SOURCE = "experimental_homework_source"
DEFAULT_TIMETABLE_DAYS = 14
MIN_TIMETABLE_DAYS = 1
MAX_TIMETABLE_DAYS = 28
DEFAULT_FETCH_CANTEEN = True
DEFAULT_EXPERIMENTAL_HOMEWORK_SOURCE = False
ISSUE_TRACKER = "https://github.com/rine77/homeassistantedupage/issues"