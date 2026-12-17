"""Use a fixed filter set so only trusted filter graphs reach mpv."""

PRESETS = {
    "flat": "",
    "bass": "lavfi=[volume=-4dB,equalizer=f=100:t=q:w=0.7:g=4]",
    "voice": "lavfi=[volume=-3dB,equalizer=f=2200:t=q:w=1:g=3]",
    "bright": "lavfi=[volume=-3dB,equalizer=f=7000:t=q:w=0.8:g=3]",
}


def cycle(state, send, session):
    choices = list(PRESETS)
    name = choices[(choices.index(state.values.get("eq", "flat")) + 1) % len(choices)]
    send("af", "set", PRESETS[name])
    state.values["eq"] = name
    if session:
        session.equalizer = name
