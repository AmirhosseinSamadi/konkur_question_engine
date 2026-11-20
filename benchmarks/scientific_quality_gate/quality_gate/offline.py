import sys


def forbid_network():
    """Fail before network/process dispatch. Never retain sensitive audit arguments."""
    attempts = []

    def audit(event, args):
        if event.startswith("socket.") or event in {
            "urllib.Request",
            "http.client.connect",
            "subprocess.Popen",
            "os.system",
        }:
            attempts.append(event)
            raise RuntimeError("Offline quality gate forbids network/process dispatch")

    sys.addaudithook(audit)
    return attempts
