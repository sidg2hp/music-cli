import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class State:
    values: dict[str, Any] = field(default_factory=dict)
    loaded: bool = False
    started: bool = False
    outcome: str = ""
    help: bool = False

    def update(self, event):
        match event.get("event"):
            case "log-message":
                # Discard raw mpv text. It can include signed URLs and credentials.
                message = event.get("text", "").lower()
                code = re.search(r"\b(401|403|404|410|429|5\d\d)\b", message)
                if code and ("http" in message or "forbidden" in message):
                    self.values["failure"] = "HTTP " + code[1]
                elif "audio output" in message or "audio device" in message:
                    self.values["failure"] = "audio output unavailable"
                elif "certificate" in message or "tls handshake" in message:
                    self.values["failure"] = "TLS connection failed"
                elif "resolve host" in message or "name resolution" in message:
                    self.values["failure"] = "host lookup failed"
            case "property-change":
                self.values[event["name"]] = event.get("data")
                if event["name"] == "time-pos" and (event.get("data") or 0) > 0:
                    self.started = True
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
                if event.get("file_error") in {
                    "loading failed",
                    "unrecognized file format",
                    "audio output initialization failed",
                    "no audio or video data played",
                }:
                    self.values.setdefault("failure", event["file_error"])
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
