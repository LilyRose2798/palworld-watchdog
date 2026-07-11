#!/bin/env python3

from base64 import b64encode
from urllib.request import urlopen, Request
from json import loads, dumps
from datetime import timedelta
from pathlib import Path
from time import sleep, time
from os import system, WEXITSTATUS

class PalworldAPI:
    def __init__(self, admin_password: str):
        token = b64encode(f"admin:{admin_password}".encode()).decode()
        self.headers: dict[str, str] = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Basic {token}",
        }
    
    def api_request(self, endpoint: str, data = None, method = None):
        with urlopen(Request(url=f"http://localhost:8212/v1/api/{endpoint}", data=data,
                             headers=self.headers, method=method)) as f:
            return f.read()

    def get_server_info(self):
        return loads(self.api_request("info"))

    def get_player_list(self):
        return loads(self.api_request("players"))

    def get_server_metrics(self):
        return loads(self.api_request("metrics"))

    def get_server_settings(self):
        return loads(self.api_request("settings"))

    def kick_player(self, userid: str, message: str) -> None:
        self.api_request("kick", dumps({ "userid": userid, "message": message }))

    def ban_player(self, userid: str, message: str) -> None:
        self.api_request("ban", dumps({"userid": userid, "message": message}))

    def unban_player(self, userid: str) -> None:
        self.api_request("unban", dumps({ "userid": userid }))

    def save_server_state(self) -> None:
        self.api_request("save", None, "POST")

    def make_announcement(self, message: str) -> None:
        self.api_request("announce", dumps({ "message": message }))

    def shutdown_server(self, waittime: int, message: str) -> None:
        self.api_request("shutdown", dumps({ "waittime": waittime, "message": message }))

    def stop_server(self) -> None:
        self.api_request("stop", None, "POST")

    def perform_shutdown_and_exit(self, reason: str):
        try:
            self.save_server_state()
            sleep(60)
            self.shutdown_server(30, f"WARNING: Shutting down in 30 seconds - Reason: {reason}")
            sleep(60)
            if WEXITSTATUS(system("pgrep PalServer-Linux")) == 1:
                print("Successfully shut down the server")
                exit(1)
            print("Server was not shut down, trying to stop...")
            self.stop_server()
            sleep(30)
            if WEXITSTATUS(system("pgrep PalServer-Linux")) == 1:
                print("Successfully force stopped the server")
                exit(2)
            print("Server was not stopped, force quitting the server process...")
            kill_exit_status = WEXITSTATUS(system("pkill PalServer-Linux"))
            if kill_exit_status == 0:
                print("Successfully force quit the server process")
                exit(3)
            if kill_exit_status == 1:
                print("No server process was found to force quit, must have already stopped")
                exit(4)
            print(f"Server could not be force quit due as pkill returned exit status {kill_exit_status}")
            exit(5)
        except Exception as e:
            print(f"ERROR: an error occurred while shutting down the server: {e}")
            print("Force quitting the server process...")
            kill_exit_status = WEXITSTATUS(system("pkill PalServer-Linux"))
            if kill_exit_status == 0:
                print("Successfully force quit the server process")
                exit(3)
            if kill_exit_status == 1:
                print("No server process was found to force quit, must have already stopped")
                exit(4)
            print(f"Server could not be force quit due as pkill returned exit status {kill_exit_status}")
            exit(5)

def main():
    api = PalworldAPI("<admin_password>")
    info = api.get_server_info()
    name = info["servername"]
    print(f"Name: {name}")
    description = info["description"]
    print(f"Description: {description}")
    version = info["version"]
    print(f"Version: {version}")
    guid: str = info["worldguid"]
    print(f"GUID: {guid}")
    metrics = api.get_server_metrics()
    uptime = timedelta(seconds=metrics["uptime"])
    print(f"Uptime: {uptime}")
    days = metrics["days"]
    print(f"Days: {days}")
    players = metrics["currentplayernum"]
    print(f"Players: {players}")
    fps = metrics["serverfps"]
    print(f"FPS: {fps}")
    frame_time = metrics["serverframetime"]
    print(f"Frame Time: {frame_time}")
    save_path = Path("Pal") / "Saved" / "SaveGames" / "0" / guid
    while True:
        sleep(60)
        try:
            print("Saving server...")
            api.save_server_state()
            print("Server save completed")
        except Exception:
            print("ERROR: Failed to save server state, shutting down")
            api.perform_shutdown_and_exit("Failed to save")
        sleep(120)
        try:
            print("Checking save modification dates...")
            ts = time() - 600
            if (save_path / "Level.sav").stat().st_ctime > ts \
                and (save_path / "LevelMeta.sav").stat().st_ctime > ts \
                and (not (save_path / "Players").exists() or
                    all(player_path.stat().st_ctime > ts \
                    for player_path in (save_path / "Players").iterdir() \
                    if "_" not in player_path.name)):
                print("Has been saved in the last 10 minutes")
            else:
                print("ERROR: Has not been saved in the last 10 minutes, shutting down")
                api.perform_shutdown_and_exit("Has not saved in the last 10 minutes")
        except Exception:
            print("ERROR: Failed to check save modification dates, shutting down")
            api.perform_shutdown_and_exit("Unable to check save modification dates")
        try:
            print("Checking backup modification dates...")
            if max((save_path / "backup" / "world").iterdir(), key=lambda p: p.stat().st_ctime) \
                    .stat().st_ctime > (time() - 3600):
                print("Has been backed up in the last 60 minutes")
            else:
                print("ERROR: Has not been backed up in the last 60 minutes, shutting down")
                api.perform_shutdown_and_exit("Has not backed up in the last 60 minutes")
        except Exception:
            print("ERROR: Failed to check backup modification dates, shutting down")
            api.perform_shutdown_and_exit("Unable to check backup modification dates")
        sleep(120)

if __name__ == "__main__":
    main()
