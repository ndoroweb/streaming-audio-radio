#!/usr/bin/env python3
import subprocess
import sys
import os
import time
import signal
import socket
import threading

try:
    import yt_dlp
except ImportError:
    print("[ERROR] yt-dlp belum terinstall. Jalankan: pip install yt-dlp")
    sys.exit(1)

ICECAST_HOST = "uk24freenew.listen2myradio.com"
ICECAST_PORT = 15849
ICECAST_PASSWORD = "Premium"
ICECAST_MOUNT = "/stream"
SAMPLE_RATE = 44100
BITRATE = "128k"
CHANNELS = 2

PLAYLIST_FILE = "playlist.txt"
LOG_FILE = "streamer.log"

running = True


def log(msg):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def signal_handler(sig, frame):
    global running
    log("Menghentikan streamer...")
    running = False


signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)
if hasattr(signal, "SIGBREAK"):
    signal.signal(signal.SIGBREAK, signal_handler)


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


def check_icecast_connection():
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(10)
        result = sock.connect_ex((ICECAST_HOST, ICECAST_PORT))
        sock.close()
        return result == 0
    except Exception:
        return False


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


def get_audio_info(url):
    ydl_opts = {
        "format": "bestaudio/best",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "retries": 3,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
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
            return title, audio_url
    except Exception as e:
        log(f"Error mengambil info audio: {e}")
        return None, None


def stream_song(audio_url, title):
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

    log(f"Streaming: {title}")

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

        while running and process.poll() is None:
            time.sleep(1)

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
        log("ERROR: ffmpeg tidak ditemukan! Install ffmpeg terlebih dahulu.")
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

    print("=" * 50)
    print("  ALAMOZIA RADIO STREAMER")
    print("  Icecast Streaming Server")
    print("=" * 50)
    print()
    print(f"  Server  : {ICECAST_HOST}:{ICECAST_PORT}")
    print(f"  Mount    : {ICECAST_MOUNT}")
    print(f"  Bitrate  : {BITRATE}")
    print(f"  Sample   : {SAMPLE_RATE} Hz")
    print(f"  Channel  : Stereo")
    print("=" * 50)
    print()

    log("Memeriksa dependencies...")
    dep_errors = check_dependencies()
    if dep_errors:
        for err in dep_errors:
            log(f"[ERROR] {err}")
        sys.exit(1)
    log("Dependencies OK")

    log(f"Mengkoneksikan ke Icecast {ICECAST_HOST}:{ICECAST_PORT}...")
    if not check_icecast_connection():
        log("[WARNING] Tidak dapat terhubung ke Icecast server!")
        log("[WARNING] Pastikan server aktif dan port benar.")
        log("[WARNING] Tetap mencoba menjalankan...")
    else:
        log("Koneksi Icecast OK")

    playlist = load_playlist(PLAYLIST_FILE)
    if not playlist:
        log("Playlist kosong! Tambahkan URL YouTube ke playlist.txt")
        log("Contoh: https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        return

    log("Memulai streaming...")
    current_index = 0
    consecutive_failures = 0
    max_failures = 5

    while running:
        url = playlist[current_index]
        log(f"Memproses [{current_index + 1}/{len(playlist)}]: {url}")

        title, audio_url = get_audio_info(url)

        if not audio_url:
            log(f"Gagal mendapatkan audio untuk: {url}, skip...")
            consecutive_failures += 1
            if consecutive_failures >= max_failures:
                log(f"[ERROR] {max_failures} lagu gagal berturut-turut, berhenti.")
                break
            current_index = (current_index + 1) % len(playlist)
            time.sleep(2)
            continue

        consecutive_failures = 0
        log(f"Lagu: {title}")
        success = stream_song(audio_url, title)

        if not success and running:
            log("Stream error, mencoba lagu berikutnya dalam 3 detik...")
            time.sleep(3)

        current_index = (current_index + 1) % len(playlist)

        if current_index == 0 and running:
            log("Playlist selesai, reload dan mengulang dari awal...")
            new_playlist = load_playlist(PLAYLIST_FILE)
            if new_playlist:
                playlist = new_playlist

    log("Streamer dihentikan.")


if __name__ == "__main__":
    main()
