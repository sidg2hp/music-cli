from dataclasses import dataclass, field
from typing import Any


@dataclass
class State:
    values: dict[str, Any] = field(default_factory=dict)
    loaded: bool = False
    outcome: str = ""
    help: bool = False

    def update(self, event):
        match event.get("event"):
            case "property-change":
                self.values[event["name"]] = event.get("data")
            case "client-message":
                if event.get("args") == ["music-next"]:
                    self.outcome = "next"
                elif event.get("args") == ["music-previous"]:
                    self.outcome = "previous"
            case "file-loaded":
                self.loaded = True
            case "shutdown":
                self.outcome = "quit"
            case "end-file":
                self.outcome = "error" if event.get("reason") == "error" else "finished"
        if event.get("request_id") == 1 and event.get("error") != "success":
            self.outcome = "error"

    @property
    def status(self):
        if self.outcome:
            return self.outcome
        if not self.loaded:
            return "Loading"
        if self.values.get("paused-for-cache"):
            return "Buffering"
        return "Paused" if self.values.get("pause") else "Playing"
