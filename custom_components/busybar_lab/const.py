"""Constants for BUSY Bar Lab."""

DOMAIN = "busybar_lab"

# Folder on the bar holding this integration's uploads and drawings.
APPLICATION_NAME = "home_assistant_lab"

ICON_SIZE = 16

SERVICE_SEND_MESSAGE = "send_message"
SERVICE_CLEAR = "clear"

ATTR_TITLE = "title"
ATTR_MESSAGE = "message"
ATTR_ICON = "icon"
ATTR_ICON_COLOR = "icon_color"
ATTR_TEXT_COLOR = "text_color"
ATTR_TITLE_COLOR = "title_color"
ATTR_FONT = "font"
ATTR_BACKGROUND_COLOR = "background_color"
ATTR_LED_COLOR = "led_color"
ATTR_SOUND = "sound"
ATTR_DURATION = "duration"
ATTR_PRIORITY = "priority"
ATTR_ICON_MODE = "icon_mode"

ICON_MODES = ["alpha", "blend"]

# Title stays small and dimmed, the message gets the larger font.
TITLE_FONT = "small"
TITLE_COLOR = (158, 158, 158)
MESSAGE_FONT = "condensed"
FONTS = ["tiny", "small", "normal", "condensed", "bold", "large", "extra_large"]
SOUNDS = ["event", "reminder", "volume"]
