"""A minimal Firefox driver over WebDriver BiDi, in a throwaway profile."""

import base64
import json
import re
import shutil
import subprocess
import tempfile
import time

from websockets.sync.client import connect

FIREFOX = shutil.which("firefox")
PREFS = {
    "browser.shell.checkDefaultBrowser": False,
    "browser.aboutwelcome.enabled": False,
    "browser.startup.page": 0,
    "browser.startup.homepage": "about:blank",
    "startup.homepage_welcome_url": "about:blank",
    "datareporting.policy.dataSubmissionEnabled": False,
    "toolkit.telemetry.reportingpolicy.firstRun": False,
    "app.update.enabled": False,
    "webgl.sanitize-unmasked-renderer": False,
}


class Firefox:
    def __init__(self, width=1366, height=768, headless=True):
        self.profile = tempfile.mkdtemp(prefix="observatory-firefox-")
        with open(f"{self.profile}/user.js", "w", encoding="utf-8") as f:
            f.writelines(f"user_pref({json.dumps(k)}, {json.dumps(v)});\n" for k, v in PREFS.items())
        command = [FIREFOX, "--no-remote", "--profile", self.profile, "--remote-debugging-port", "0"]
        self.process = subprocess.Popen(command + ["--headless"] * headless, text=True,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.socket, self.count, self.events = None, 0, []
        try:
            for line in self.process.stderr:
                if found := re.search(r"WebDriver BiDi listening on (ws://\S+)", line):
                    break
            else:
                raise RuntimeError("Firefox did not start")
            self.socket = connect(found[1] + "/session", max_size=None, origin=None).__enter__()
            self.send("session.new", capabilities={})
            self.send("session.subscribe", events=["log.entryAdded", "network.beforeRequestSent"])
            self.tab = self.send("browsingContext.getTree")["contexts"][0]["context"]
            if headless:
                self.resize(width, height)
        except BaseException:
            self.close()
            raise

    def send(self, method, **params):
        self.count += 1
        self.socket.send(json.dumps({"id": self.count, "method": method, "params": params}))
        while True:
            reply = json.loads(self.socket.recv(timeout=120))
            if reply.get("type") == "event":
                self.events.append(reply)
            elif reply.get("id") == self.count:
                if reply["type"] == "error":
                    raise RuntimeError(f"{method}: {reply['error']}: {reply['message']}")
                return reply["result"]

    def resize(self, width, height):
        self.send("browsingContext.setViewport", context=self.tab,
                  viewport={"width": width, "height": height})

    def open(self, url):
        self.events.clear()
        self.send("browsingContext.navigate", context=self.tab, url=url, wait="complete")

    def run(self, script):
        """Run the body of an async function in the page; its return value must be JSON."""
        reply = self.send("script.callFunction", awaitPromise=True, target={"context": self.tab},
                          functionDeclaration=f"async () => JSON.stringify(await (async () => {{{script}}})())")
        if reply["type"] == "exception":
            raise RuntimeError(reply["exceptionDetails"]["text"])
        value = reply["result"].get("value")
        return None if value is None else json.loads(value)

    def mouse(self, *actions):
        self.send("input.performActions", context=self.tab, actions=[{
            "type": "pointer", "id": "mouse", "actions": list(actions)}])

    def move(self, x, y):
        self.mouse({"type": "pointerMove", "x": round(x), "y": round(y)})

    def click(self, x, y):
        self.mouse({"type": "pointerMove", "x": round(x), "y": round(y)},
                   {"type": "pointerDown", "button": 0}, {"type": "pointerUp", "button": 0})

    def key(self, value):
        self.send("input.performActions", context=self.tab, actions=[{
            "type": "key", "id": "keys",
            "actions": [{"type": "keyDown", "value": value}, {"type": "keyUp", "value": value}]}])

    def screenshot(self, path):
        self.run("for (let i = 0; i < 3; i++) await new Promise(requestAnimationFrame)")
        data = self.send("browsingContext.captureScreenshot", context=self.tab)["data"]
        with open(path, "wb") as f:
            f.write(base64.b64decode(data))

    def errors(self):
        return [e["params"]["text"] for e in self.events
                if e["method"] == "log.entryAdded" and e["params"]["level"] == "error"
                and e["params"]["source"].get("context") == self.tab]

    def requests(self):
        return [e["params"]["request"]["url"] for e in self.events
                if e["method"] == "network.beforeRequestSent" and e["params"]["context"] == self.tab]

    def close(self):
        if self.socket:
            self.socket.close()
        self.process.terminate()
        try:
            self.process.wait(15)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        for _ in range(5):
            shutil.rmtree(self.profile, ignore_errors=True)
            time.sleep(0.2)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
