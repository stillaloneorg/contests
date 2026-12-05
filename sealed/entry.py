"""PID 1: end the entry's processes before collecting its capped result."""
import errno
import os
import signal
import stat
import subprocess
import sys


def collect(path, limit):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as error:
        return (11 if error.errno == errno.ENOENT else 12), b''
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            return 12, b''
        if info.st_size > limit:
            return 13, b''
        data = bytearray()
        while len(data) <= limit:
            chunk = os.read(fd, min(65536, limit + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
        if len(data) > limit:
            return 13, b''
        return 0, bytes(data)
    except OSError:
        return 12, b''
    finally:
        os.close(fd)


def main():
    # Running kill(-1) outside the container's PID namespace is never safe.
    if os.getpid() != 1 or len(sys.argv) != 2:
        return 10
    try:
        child = subprocess.run([sys.executable, '/entry/detect.py', sys.argv[1],
                                '/out/result.json'], stdout=sys.stderr, stderr=sys.stderr)
        exit_code = child.returncode
    except OSError:
        exit_code = 10
    finally:
        try:
            os.kill(-1, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if exit_code:
        return 10
    code, data = collect('/out/result.json', int(os.environ['SA_RESULT_BYTES']))
    if code == 0:
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    return code


if __name__ == '__main__':
    sys.exit(main())
