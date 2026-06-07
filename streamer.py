#!/usr/bin/env python3
import subprocess
import sys
import os
import time
import signal
import socket
import threading
import shutil

os.environ["PYTHONIOENCODING"] = "utf-8"

try:
    import yt_dlp
except ImportError:
    print("[ERROR] yt-dlp belum terinstall. Jalankan: pip install yt-dlp")
    sys.exit(1)

ICECAST_HOST = "uk24freenew.listen2myradio.com"
ICECAST_PORT = 15849
ICECAST_PASSWORD = "Premium123"
ICECAST_MOUNT = "/stream"
SAMPLE_RATE = 44100
BITRATE = "128k"
CHANNELS = 2

PLAYLIST_FILE = "playlist.txt"
LOG_FILE = "streamer.log"
COOKIES_FILE = "cookies.txt"

running = True
connection_status = "DISCONNECTED"
stream_start_time = None
current_song_title = ""
current_song_index = 0
total_songs = 0


def log(msg):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    try:
        sys.stdout.buffer.write((line + "\n").encode("utf-8", errors="replace"))
    except Exception:
        print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def signal_handler(sig, frame):
    global running
    running = False


signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)
if hasattr(signal, "SIGBREAK"):
    signal.signal(signal.SIGBREAK, signal_handler)


def get_terminal_width():
    try:
        return shutil.get_terminal_size().columns
    except Exception:
        return 60


def clear_line():
    w = get_terminal_width()
    sys.stdout.buffer.write(b"\r" + b" " * w + b"\r")
    sys.stdout.flush()


def write_utf8(text):
    try:
        sys.stdout.buffer.write(text.encode("utf-8", errors="replace"))
        sys.stdout.flush()
    except Exception:
        try:
            print(text, end="", flush=True)
        except Exception:
            pass


def format_duration(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def print_banner():
    banner = """
\x1b[36m╔══════════════════════════════════════════════════════════╗
║                                                          ║
║   █████╗ ██╗      █████╗ ███╗   ███╗ ██████╗ ███████╗██╗ █████╗ ║
║  ██╔══██╗██║     ██╔══██╗████╗ ████║██╔═══██╗╚══███╔╝██║██╔══██╗║
║  ███████║██║     ███████║██╔████╔██║██║   ██║  ███╔╝ ██║███████║║
║  ██╔══██║██║     ██╔══██║██║╚██╔╝██║██║   ██║ ███╔╝  ██║██╔══██║║
║  ██║  ██║███████╗██║  ██║██║ ╚═╝ ██║╚██████╔╝███████╗██║██║  ██║║
║  ╚═╝  ╚═╝╚════╝╚═╝  ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚══════╝╚═╝╚═╝  ╚═╝║
║                                                          ║
║              \x1b[33mR A D I O   S T R E A M E R\x1b[36m               ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝\x1b[0m"""
    write_utf8(banner + "\n")


def print_server_info():
    w = 58
    write_utf8(f"\x1b[36m╔{'═' * (w - 2)}╗\x1b[0m\n")
    write_utf8(f"\x1b[36m║\x1b[0m  \x1b[1m\x1b[37mSERVER CONFIG\x1b[0m{' ' * (w - 17)}\x1b[36m║\x1b[0m\n")
    write_utf8(f"\x1b[36m╠{'═' * (w - 2)}╣\x1b[0m\n")
    rows = [
        f"  Server   : {ICECAST_HOST}:{ICECAST_PORT}",
        f"  Mount    : {ICECAST_MOUNT}",
        f"  Bitrate  : {BITRATE}",
        f"  Sample   : {SAMPLE_RATE} Hz",
        f"  Channel  : Stereo",
        f"  Encoder  : MP3",
    ]
    for row in rows:
        pad = w - 2 - len(row)
        write_utf8(f"\x1b[36m║\x1b[0m{row}{' ' * max(pad, 1)}\x1b[36m║\x1b[0m\n")
    write_utf8(f"\x1b[36m╚{'═' * (w - 2)}╝\x1b[0m\n\n")


def print_status_bar():
    global connection_status, stream_start_time, current_song_title
    global current_song_index, total_songs

    while running:
        time.sleep(3)
        if not running:
            break

        w = get_terminal_width()
        connected = check_icecast_connection()

        if connected:
            connection_status = "CONNECTED"
            status_icon = "\x1b[32m●\x1b[0m"
            status_text = "\x1b[32mCONNECTED\x1b[0m"
        else:
            connection_status = "DISCONNECTED"
            status_icon = "\x1b[31m●\x1b[0m"
            status_text = "\x1b[31mDISCONNECTED\x1b[0m"

        uptime = ""
        if stream_start_time:
            elapsed = time.time() - stream_start_time
            uptime = f"Uptime: {format_duration(elapsed)}"

        track = f"[{current_song_index}/{total_songs}]"

        short_title = current_song_title
        if len(short_title) > 30:
            short_title = short_title[:27] + "..."

        parts = [
            f" {status_icon} {status_text}",
            f" Track {track}",
            f" {short_title}",
            f" {uptime}",
        ]
        line = " │".join(parts)

        max_content = w - 4
        if len(line) > max_content:
            line = line[:max_content - 3] + "..."

        clear_line()
        write_utf8(f"\x1b[90m┌{'─' * (w - 2)}┐\x1b[0m\n")
        write_utf8(f"\x1b[90m│\x1b[0m{line}\x1b[0m")
        pad = w - 2 - len(line.replace("\x1b[", "").replace("m", "§"))
        if pad > 0:
            write_utf8(f"\x1b[90m{' ' * pad}│\x1b[0m")
        write_utf8(f"\n\x1b[90m└{'─' * (w - 2)}┘\x1b[0m")
        write_utf8(f"\x1b[{3}A")


def print_now_playing(title, index, total):
    global current_song_title, current_song_index, total_songs, stream_start_time
    current_song_title = title
    current_song_index = index
    total_songs = total
    stream_start_time = time.time()

    w = 58

    title_display = title
    if len(title_display) > w - 16:
        title_display = title_display[: w - 19] + "..."

    write_utf8(f"\n\x1b[32m╔{'═' * (w - 2)}╗\x1b[0m\n")
    write_utf8(f"\x1b[32m║\x1b[0m  \x1b[1m\x1b[32m▶ NOW PLAYING\x1b[0m{' ' * (w - 17)}\x1b[32m║\x1b[0m\n")
    write_utf8(f"\x1b[32m╠{'═' * (w - 2)}╣\x1b[0m\n")
    write_utf8(f"\x1b[32m║\x1b[0m  \x1b[1m\x1b[37m{title_display}\x1b[0m{' ' * max(w - 4 - len(title_display), 1)}\x1b[32m║\x1b[0m\n")

    meta_line = f"  Track [{index}/{total}]  │  {BITRATE}  │  MP3  │  {SAMPLE_RATE}Hz"
    pad = w - 2 - len(meta_line)
    write_utf8(f"\x1b[32m║\x1b[0m{meta_line}{' ' * max(pad, 1)}\x1b[32m║\x1b[0m\n")

    server_line = f"  {ICECAST_HOST}:{ICECAST_PORT}{ICECAST_MOUNT}"
    pad = w - 2 - len(server_line)
    write_utf8(f"\x1b[32m║\x1b[0m{server_line}{' ' * max(pad, 1)}\x1b[32m║\x1b[0m\n")

    write_utf8(f"\x1b[32m╚{'═' * (w - 2)}╝\x1b[0m\n")

    eq_line = "  ▸ "
    bars = ["▁", "▃", "▄", "▅", "▆", "▇", "█", "▇", "▆", "▅", "▄", "▃"]
    for b in bars:
        eq_line += f"\x1b[32m{b}\x1b[0m "
    write_utf8(eq_line + "\n\n")


def print_stream_stopped():
    w = 58
    write_utf8(f"\n\x1b[31m╔{'═' * (w - 2)}╗\x1b[0m\n")
    write_utf8(f"\x1b[31m║\x1b[0m  \x1b[1m\x1b[31m■ STREAM STOPPED\x1b[0m{' ' * (w - 21)}\x1b[31m║\x1b[0m\n")
    if stream_start_time:
        elapsed = time.time() - stream_start_time
        dur = f"  Duration: {format_duration(elapsed)}"
        pad = w - 2 - len(dur)
        write_utf8(f"\x1b[31m║\x1b[0m{dur}{' ' * max(pad, 1)}\x1b[31m║\x1b[0m\n")
    write_utf8(f"\x1b[31m╚{'═' * (w - 2)}╝\x1b[0m\n\n")


def animate_connecting():
    frames = ["◐", "◓", "◑", "◒"]
    colors = ["\x1b[33m", "\x1b[36m", "\x1b[33m", "\x1b[36m"]
    for i in range(8):
        if not running:
            return
        f = frames[i % len(frames)]
        c = colors[i % len(colors)]
        clear_line()
        write_utf8(f"\r  {c}{f}\x1b[0m Mengkoneksikan ke Icecast server...")
        time.sleep(0.3)
    clear_line()
    write_utf8(b"\r")


def check_icecast_connection():
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        result = sock.connect_ex((ICECAST_HOST, ICECAST_PORT))
        sock.close()
        return result == 0
    except Exception:
        return False


def check_dependencies():
    errors = []
    try:
        subprocess.run(
            ["ffmpeg", "-version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
        )
    except FileNotFoundError:
        errors.append("ffmpeg tidak ditemukan. Install: winget install ffmpeg")
    except Exception as e:
        errors.append(f"ffmpeg error: {e}")

    try:
        import yt_dlp
        _ = yt_dlp.version.__version__
    except ImportError:
        errors.append("yt-dlp belum terinstall. Jalankan: pip install yt-dlp")

    return errors


def load_playlist(filepath):
    urls = []
    if not os.path.exists(filepath):
        log(f"File playlist tidak ditemukan: {filepath}")
        return urls
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                urls.append(line)
    log(f"Dimuat {len(urls)} lagu dari playlist")
    return urls


def build_ydl_opts_list():
    base = {
        "format": "bestaudio/best",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "retries": 2,
        "js_runtimes": {"node": {}},
        "remote_components": ["ejs:github"],
    }
    strategies = []
    if os.path.exists(COOKIES_FILE):
        strategies.append({**base, "cookiefile": COOKIES_FILE})
    strategies.append({
        **base,
        "extractor_args": {"youtube": {"player_client": ["web"]}},
    })
    strategies.append({
        **base,
        "extractor_args": {"youtube": {"player_client": ["mweb"]}},
    })
    strategies.append({**base})
    return strategies


def get_audio_info(url):
    strategies = build_ydl_opts_list()
    for i, opts in enumerate(strategies):
        client = opts.get("extractor_args", {}).get("youtube", {}).get(
            "player_client", [None]
        )
        label = opts.get("cookiefile", f"player_client={client[0]}")
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                title = info.get("title", "Unknown")
                audio_url = info.get("url", None)
                if not audio_url:
                    formats = info.get("formats", [])
                    audio_formats = [
                        f for f in formats
                        if f.get("acodec") != "none" and f.get("url")
                    ]
                    if audio_formats:
                        audio_formats.sort(
                            key=lambda x: x.get("abr", 0) or 0, reverse=True
                        )
                        audio_url = audio_formats[0]["url"]
                if audio_url:
                    return title, audio_url
        except Exception:
            continue
    return None, None


def stream_song(audio_url, title, index, total):
    icecast_url = (
        f"icecast://source:{ICECAST_PASSWORD}"
        f"@{ICECAST_HOST}:{ICECAST_PORT}{ICECAST_MOUNT}"
    )

    ffmpeg_cmd = [
        "ffmpeg",
        "-re",
        "-reconnect", "1",
        "-reconnect_streamed", "1",
        "-reconnect_delay_max", "5",
        "-i", audio_url,
        "-vn",
        "-acodec", "libmp3lame",
        "-ab", BITRATE,
        "-ar", str(SAMPLE_RATE),
        "-ac", str(CHANNELS),
        "-f", "mp3",
        "-content_type", "audio/mpeg",
        "-ice_name", "Alamozia Radio",
        "-ice_description", "Alamozia Streaming Radio",
        "-ice_genre", "Various",
        "-ice_url", f"http://{ICECAST_HOST}",
        icecast_url,
    ]

    print_now_playing(title, index, total)

    try:
        process = subprocess.Popen(
            ffmpeg_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        stderr_thread = threading.Thread(
            target=read_ffmpeg_output, args=(process,), daemon=True
        )
        stderr_thread.start()

        time.sleep(2)
        if process.poll() is not None:
            log(f"ffmpeg gagal start (exit code {process.returncode})")
            print_stream_stopped()
            return False

        while running and process.poll() is None:
            time.sleep(1)

        print_stream_stopped()

        if not running:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            return True

        if process.returncode != 0:
            log(f"ffmpeg berhenti dengan kode: {process.returncode}")
            return False

        return True

    except FileNotFoundError:
        log("ERROR: ffmpeg tidak ditemukan!")
        return False
    except Exception as e:
        log(f"Error streaming: {e}")
        return False


def read_ffmpeg_output(process):
    try:
        for line in iter(process.stderr.readline, b""):
            if not running:
                break
            decoded = line.decode("utf-8", errors="replace").strip()
            if "error" in decoded.lower() and "size=" not in decoded:
                log(f"[ffmpeg] {decoded}")
    except Exception:
        pass


def main():
    global running

    print_banner()
    print_server_info()

    log("Memeriksa dependencies...")
    dep_errors = check_dependencies()
    if dep_errors:
        for err in dep_errors:
            write_utf8(f"  \x1b[31m✗ {err}\x1b[0m\n")
        sys.exit(1)
    write_utf8("  \x1b[32m✓\x1b[0m Dependencies OK\n")

    animate_connecting()

    if check_icecast_connection():
        write_utf8(f"  \x1b[32m●\x1b[0m Icecast {ICECAST_HOST}:{ICECAST_PORT} \x1b[32mCONNECTED\x1b[0m\n")
    else:
        write_utf8(f"  \x1b[31m●\x1b[0m Icecast {ICECAST_HOST}:{ICECAST_PORT} \x1b[31mDISCONNECTED\x1b[0m\n")
        write_utf8(f"  \x1b[33m⚠ Server mungkin offline, tetap mencoba...\x1b[0m\n")

    if os.path.exists(COOKIES_FILE):
        write_utf8(f"  \x1b[32m✓\x1b[0m Cookies: {COOKIES_FILE}\n")
    else:
        write_utf8(f"  \x1b[33m▸\x1b[0m Mode: player_client fallback (tanpa cookies)\n")

    playlist = load_playlist(PLAYLIST_FILE)
    if not playlist:
        write_utf8(f"\n  \x1b[31m✗ Playlist kosong!\x1b[0m\n")
        write_utf8(f"  Tambahkan URL YouTube ke playlist.txt\n")
        return

    write_utf8(f"  \x1b[32m✓\x1b[0m {len(playlist)} lagu dimuat\n")

    status_thread = threading.Thread(target=print_status_bar, daemon=True)
    status_thread.start()

    write_utf8(f"\n  \x1b[36m▸ Memulai streaming...\x1b[0m\n\n")

    current_index = 0
    consecutive_failures = 0
    max_failures = 5

    while running:
        url = playlist[current_index]
        log(f"Memproses [{current_index + 1}/{len(playlist)}]: {url}")

        title, audio_url = get_audio_info(url)

        if not audio_url:
            write_utf8(f"  \x1b[31m✗\x1b[0m Gagal: {url}\n")
            consecutive_failures += 1
            if consecutive_failures >= max_failures:
                write_utf8(f"\n  \x1b[31m✗ {max_failures} lagu gagal berturut-turut, berhenti.\x1b[0m\n")
                break
            current_index = (current_index + 1) % len(playlist)
            time.sleep(2)
            continue

        consecutive_failures = 0
        success = stream_song(audio_url, title, current_index + 1, len(playlist))

        if not success and running:
            write_utf8(f"  \x1b[33m⚠\x1b[0m Stream error, lagu berikutnya dalam 3 detik...\n")
            time.sleep(3)

        current_index = (current_index + 1) % len(playlist)

        if current_index == 0 and running:
            write_utf8(f"\n  \x1b[36m▸ Playlist selesai, reload dan mengulang...\x1b[0m\n")
            new_playlist = load_playlist(PLAYLIST_FILE)
            if new_playlist:
                playlist = new_playlist

    write_utf8(f"\n\x1b[31m  ■ Streamer dihentikan.\x1b[0m\n\n")


if __name__ == "__main__":
    main()
