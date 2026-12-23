"""Die Designs: Tafkardarso als Vorgabe und die Farbprofile des N8 Designs (aus dem N8-Client)."""

_FIELDS = ("name", "accent", "accent2", "bg", "glow1", "glow2", "glow3", "text")

THEMES = {
    key: dict(zip(_FIELDS, (name, *(f"#{c}" for c in colors.split()))), light=key == "daylight", family="tafkardarso" if key == "tafkardarso" else "n8")
    for key, name, colors in (
        ("tafkardarso", "Tafkardarso", "38C6FF C77DFF 04051A 1E6BFF B02BFF 00C8FF F4F8FF"),
        ("n8", "N8 Night", "5AC8FA 9BD8FF 070B17 0A84FF BF5AF2 30D158 F5F7FB"),
        ("ocean", "Ocean", "22D3EE 99F6E4 04121C 0EA5E9 14B8A6 3B82F6 EFFBFA"),
        ("aurora", "Aurora", "34D399 BEF264 04130E 10B981 22D3EE A3E635 F0FDF4"),
        ("ember", "Ember", "FB923C FDE68A 140906 F97316 EF4444 FACC15 FFF7ED"),
        ("violet", "Violet", "C084FC F0ABFC 0D0918 8B5CF6 EC4899 6366F1 FAF5FF"),
        ("graphite", "Graphite", "A3B1C6 E2E8F0 0B0C0F 64748B 475569 94A3B8 F1F5F9"),
        ("daylight", "Daylight", "0A6FD6 5E5CE6 EEF3F9 7CC4FF D6B4FF 9DE8B6 152235"),
    )
}
GREEN, AMBER, ORANGE, RED = "#30D158", "#FFD60A", "#FF9F0A", "#FF453A"


def battery_color(percent: int, charging: bool = False) -> str:
    if charging:
        return "#5AC8FA"
    return RED if percent <= 15 else ORANGE if percent <= 30 else AMBER if percent <= 45 else GREEN
