# Every home's time zone for now (NFR-10); `home.time_zone` keeps it per home.
DEFAULT_TIME_ZONE = "Asia/Dhaka"

# The new-home checklist, in order (FR-95). The web shows each step's words.
SETUP_STEPS = ("home_created", "landlord", "members", "rooms", "rules", "bills")

# Rooms (Phase 2). A room name is shorter than other names; beds are capped
# in the API to catch typos (the database only needs at least 1).
ROOM_NAME_MAX = 40
ROOM_BEDS_MAX = 50
# Home rules: months of deposit and of notice (FR-28).
RULE_MONTHS_MAX = 12

ROOM_NAME_TAKEN = "There's already a room called {name}."
ROOM_NOT_FOUND = "Room not found."
ROOM_FULL = "{name} is full: {beds}."
ROOM_FULL_NOW = "{name} is full now."
ROOM_HAS_PEOPLE = "Move its people to another room first."
BEDS_BELOW_PEOPLE = "{name} has {people} people in it; it needs at least {people} beds."
ALREADY_IN_ROOM = "They're already in {name}."
ROOM_MONTHS = "Choose {months}."
ROOM_TOO_EARLY = "They join in {joins}. Choose their room from {month} on."
NOT_IN_ROOM = "They aren't in this room."
HAS_A_ROOM = "They have a room, so they share the rent already."
OWNER_SHARES_RENT = "Only the owner can include someone in the rent."
MOVE_NOT_LIVING_HERE = "They don't live in this home."
MOVE_PAST_MEMBER = "Reactivate them first."

# Home & landlord (Phase 2, groups 3 and 12).
ADDRESS_MAX = 200
RENT_REASON_MAX = 200
# How far ahead a landlord's rent change may start.
RENT_CHANGE_MONTHS_AHEAD = 12
PHOTO_NOT_FOUND = "Photo not found."
# The current photos of a home and of a room; removed ones don't count
# (B109, B114).
HOME_PHOTOS_MAX = 5
ROOM_PHOTOS_MAX = 5
PHOTOS_OVER = "A {whose} can have {most} photos. You can add {left} more."
PHOTOS_FULL = "A {whose} can have {most} photos. Remove one first."
PHOTO_IN_USE = "That photo is already in use; upload it again."
RENT_CHANGE_NOT_FOUND = "There's no rent change from that month."
RENT_STARTED = "This rent has started. Correct the monthly rent instead."
RENT_NOT_SET = "Set the monthly rent first."
RENT_CHANGE_MONTH = (
    "Choose one of the months after the current rent began, up to 12 months ahead."
)

# A month a page offers: the home's first month to this month (B73).
MONTH_NOT_OFFERED = "Choose a month from {first} to {last}."
