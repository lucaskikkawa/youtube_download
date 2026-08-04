#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
YouTube Downloader Ultimate - Smart Logic + GUI
"""

import os
import sys
import re
import shutil
import platform
import subprocess
import time
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import urllib.request
import json

# ======================= DEPENDENCIES =======================

try:
    import customtkinter as ctk
except ImportError:
    print("Instalando interface gráfica (customtkinter)... Isso acontecerá apenas uma vez.")
    subprocess.run([sys.executable, "-m", "pip", "install", "-U", "customtkinter"], check=False)
    try:
        import customtkinter as ctk
    except ImportError:
        print("Erro: não foi possível instalar 'customtkinter'. Instale manualmente com 'pip install customtkinter'.")
        sys.exit(1)

# ======================= CONFIGURATION =======================

class Config:
    OUTPUT_DIR = (Path.home() / "Videos" / "Youtube_Download").resolve()
    MAX_RETRIES = 5
    ENV_COOKIES = os.environ.get('YTDL_COOKIES')
    ENV_BROWSER = os.environ.get('YTDL_BROWSER')

    @staticmethod
    def get_cookies_path() -> Optional[Path]:
        if Config.ENV_COOKIES:
            p = Path(Config.ENV_COOKIES).expanduser()
            return p if p.exists() else None
        local = Path(__file__).with_name('cookies.txt')
        return local if local.exists() else None

# ======================= CORE LOGIC =======================

def find_ffmpeg() -> Optional[str]:
    if shutil.which("ffmpeg"): return "ffmpeg"
    if os.path.exists("ffmpeg.exe"): return "ffmpeg.exe"
    local_app_data = os.environ.get('LOCALAPPDATA')
    if local_app_data:
        winget_path = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
        if winget_path.exists():
            for p in winget_path.rglob("ffmpeg.exe"):
                return str(p)
    return None

def format_time(seconds):
    if not seconds: return "N/A"
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}h{m:02d}m{s:02d}s" if h else f"{m}m{s:02d}s"

def clean_filename(name):
    return re.sub(r"[\\/:*?\"<>|]", "_", name)[:150]

class YouTubeDownloader:
    def __init__(self, log_callback=None, progress_callback=None):
        self.log_callback = log_callback or (lambda x: None)
        self.progress_callback = progress_callback or (lambda p, s, e: None)
        
        try:
            import yt_dlp
            self.ytdl = yt_dlp
        except ImportError:
            self.log_callback("❌ ERRO CRÍTICO: yt-dlp não encontrado. A atualização falhou.")
            raise Exception("yt-dlp missing")
            
        Config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        if not find_ffmpeg():
            self.log_callback("⚠️ AVISO: FFmpeg não encontrado. Downloads em alta resolução (1080p+) falharão ao fundir áudio e vídeo.")

    def get_opts(self, outtmpl: str, client_key: str = 'web') -> Dict:
        class Logger:
            def __init__(self, cb): self.cb = cb
            def debug(self, msg): pass
            def warning(self, msg): pass
            def error(self, msg):
                # Removido o filtro silencioso de 403 para que o usuário veja a causa real do problema
                self.cb(f"Erro yt-dlp: {msg}")

        opts = {
            'quiet': True,
            'no_warnings': True,
            'noprogress': True,
            'outtmpl': outtmpl,
            'retries': Config.MAX_RETRIES,
            'logger': Logger(self.log_callback),
            'concurrent_fragment_downloads': 8,
            'writethumbnail': False,
            'merge_output_format': 'mp4',
            'noplaylist': True,
        }

        if client_key == 'android':
            opts['extractor_args'] = {'youtube': {'player_client': ['android', 'android_creator']}}
        elif client_key == 'ios':
            opts['extractor_args'] = {'youtube': {'player_client': ['ios']}}
        elif client_key == 'tv':
            opts['extractor_args'] = {'youtube': {'player_client': ['tv']}}

        cookies = Config.get_cookies_path()
        if cookies: opts['cookiefile'] = str(cookies)
        
        if Config.ENV_BROWSER:
            browser, _, profile = Config.ENV_BROWSER.partition(':')
            opts['cookiesfrombrowser'] = (browser, profile if profile else None, None, None)
            
        ffmpeg_loc = find_ffmpeg()
        if ffmpeg_loc and ffmpeg_loc not in ("ffmpeg", "ffmpeg.exe"):
            opts['ffmpeg_location'] = ffmpeg_loc
            
        return opts

    def extract_info(self, url: str) -> Dict[str, Any]:
        self.log_callback("🔍 Analisando link (Tentando Web Client)...")
        try:
            with self.ytdl.YoutubeDL(self.get_opts("%(title)s.%(ext)s", 'web')) as ydl:
                return ydl.extract_info(url, download=False)
        except Exception:
            self.log_callback("⚠️ Web bloqueado. Tentando Android Client...")
            with self.ytdl.YoutubeDL(self.get_opts("%(title)s.%(ext)s", 'android')) as ydl:
                return ydl.extract_info(url, download=False)

    def download_smart(self, url: str, target_height: int, output_base: Path):
        if target_height > 0:
            # String de formato mais flexível: tenta a altura exata, se não achar cai para a melhor disponível
            fmt_str = f"bestvideo[height<={target_height}]+bestaudio/bestvideo+bestaudio/best"
        else:
            fmt_str = "bestvideo+bestaudio/best"

        strategies = [("Web (Padrão)", "web"), ("Android", "android"), ("iOS", "ios")]

        def progress_hook(d):
            if d['status'] == 'downloading':
                try:
                    total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
                    downloaded = d.get('downloaded_bytes') or 0
                    pct = (downloaded / total) if total else 0
                    speed = d.get('_speed_str', 'N/A')
                    eta = d.get('_eta_str', 'N/A')
                    self.progress_callback(pct, speed, eta)
                except: pass
            elif d['status'] == 'finished':
                self.progress_callback(1.0, "Etapa concluída", "0s")
                time.sleep(2)
                
        def postprocessor_hook(d):
            if d['status'] == 'finished':
                self.progress_callback(1.0, "Processamento (FFmpeg)", "0s")
                time.sleep(2)

        last_error = None

        for label, client in strategies:
            self.log_callback(f"⬇️ Baixando {target_height}p via {label}...")
            
            opts = self.get_opts(str(output_base.with_suffix('.%(ext)s')), client)
            opts['format'] = fmt_str
            opts['progress_hooks'] = [progress_hook]
            opts['postprocessor_hooks'] = [postprocessor_hook]
            
            try:
                with self.ytdl.YoutubeDL(opts) as ydl:
                    error_code = ydl.download([url])
                
                if error_code == 0:
                    candidates = [c for c in output_base.parent.iterdir() if c.is_file() and c.name.startswith(f"{output_base.name}.")]
                    candidates = [c for c in candidates if c.suffix not in ('.part', '.ytdl')]
                    if candidates:
                        final_file = max(candidates, key=lambda p: p.stat().st_size)
                        self.log_callback(f"✅ Sucesso com {label}!")
                        return final_file
                    else:
                        raise Exception("Download concluído, mas arquivo final não encontrado.")
                else:
                    raise Exception(f"yt-dlp retornou erro (código {error_code})")
            except Exception as e:
                last_error = e
                self.log_callback(f"⚠️ Falha com {label}. Tentando próximo...")
                time.sleep(1)

        raise FileNotFoundError(f"Falha em todas as configurações de clientes. Erro final: {last_error}")

# ======================= GUI APP =======================

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("YouTube Downloader Smart")
        self.geometry("700x550")
        ctk.set_appearance_mode("dark")  # Modo Escuro
        ctk.set_default_color_theme("blue")

        # Fonts
        self.font_title = ctk.CTkFont(size=24, weight="bold")
        self.font_normal = ctk.CTkFont(size=14)

        self.setup_ui()
        self.check_updates_thread()

    def setup_ui(self):
        # Top Frame
        self.top_frame = ctk.CTkFrame(self)
        self.top_frame.pack(pady=20, padx=20, fill="x")
        
        self.title_label = ctk.CTkLabel(self.top_frame, text="▶ YouTube Downloader", font=self.font_title)
        self.title_label.pack(pady=10)

        # Main Content Frame
        self.content_frame = ctk.CTkFrame(self)
        self.content_frame.pack(pady=10, padx=20, fill="both", expand=True)

        # URL Section
        self.url_label = ctk.CTkLabel(self.content_frame, text="Cole a URL do YouTube:", font=self.font_normal)
        self.url_label.pack(pady=(20, 5))
        
        self.url_entry = ctk.CTkEntry(self.content_frame, width=500, font=self.font_normal)
        self.url_entry.pack(pady=5)

        self.analyze_btn = ctk.CTkButton(self.content_frame, text="Download", command=self.start_analyze, font=self.font_normal)
        self.analyze_btn.pack(pady=15)

        # Options Section (Hidden initially)
        self.options_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        
        self.video_info_label = ctk.CTkLabel(self.options_frame, text="", font=self.font_normal, text_color="gray")
        self.video_info_label.pack(pady=5)

        self.quality_var = ctk.StringVar(value="Escolha a Qualidade")
        self.quality_combo = ctk.CTkComboBox(self.options_frame, variable=self.quality_var, width=250, font=self.font_normal)
        self.quality_combo.pack(pady=10)

        self.download_btn = ctk.CTkButton(self.options_frame, text="⬇ Iniciar Download", command=self.start_download, font=self.font_normal)
        self.download_btn.pack(pady=10)

        # Progress Section
        self.progress_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        
        self.progress_label = ctk.CTkLabel(self.progress_frame, text="Aguardando...", font=self.font_normal)
        self.progress_label.pack(pady=5)
        
        self.progress_bar = ctk.CTkProgressBar(self.progress_frame, width=500)
        self.progress_bar.set(0)
        self.progress_bar.pack(pady=5)

        # Bottom Buttons
        self.bottom_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.bottom_frame.pack(pady=10, fill="x")
        
        self.bottom_frame.grid_columnconfigure(0, weight=1)
        self.bottom_frame.grid_columnconfigure(1, weight=1)
        self.bottom_frame.grid_columnconfigure(2, weight=1)

        self.credit_label = ctk.CTkLabel(self.bottom_frame, text="Criado por Lucas Kikkawa, versão 1.5", font=ctk.CTkFont(size=10), text_color="gray")
        self.credit_label.grid(row=0, column=0, sticky="w", padx=20)

        self.exit_btn = ctk.CTkButton(self.bottom_frame, text="Sair", command=self.destroy, font=self.font_normal, fg_color="#C0392B", hover_color="#922B21")
        self.exit_btn.grid(row=0, column=1)

        # Log Box
        self.log_box = ctk.CTkTextbox(self.content_frame, height=100, font=ctk.CTkFont(family="Consolas", size=12))
        self.log_box.pack(pady=10, padx=10, fill="x", side="bottom")
        self.log_box.configure(state="disabled")

    def log(self, msg):
        def _append():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", msg + "\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        self.after(0, _append)

    def set_progress(self, pct, speed, eta):
        def _update():
            self.progress_bar.set(pct)
            self.progress_label.configure(text=f"{pct*100:.1f}% | Vel: {speed} | Restante: {eta}")
        self.after(0, _update)

    def check_updates_thread(self):
        self.url_entry.configure(state="disabled")
        self.analyze_btn.configure(state="disabled")
        self.log("🔄 Verificando se há atualizações do yt-dlp...")
        threading.Thread(target=self._update_task, daemon=True).start()

    def _update_task(self):
        try:
            try:
                import yt_dlp
                current_version = yt_dlp.version.__version__
            except ImportError:
                current_version = "0.0.0"

            req = urllib.request.Request(
                "https://pypi.org/pypi/yt-dlp/json",
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
            )
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read())
                latest_version = data['info']['version']
                
            def norm(v): return '.'.join(str(int(x)) if x.isdigit() else x for x in v.split('.'))
                
            if norm(current_version) == norm(latest_version):
                self.log(f"✅ yt-dlp está na versão mais recente ({current_version}).")
                self.after(0, self._enable_ui)
                return
                
            self.log(f"⬇ Nova versão disponível ({latest_version}). Instalando...")
            cmd = [sys.executable, "-m", "pip", "install", "-U", "yt-dlp"]
            result = subprocess.run(cmd, capture_output=True, text=True, check=False)
            
            if result.returncode == 0:
                self.log("✅ Atualização concluída com sucesso!")
                self.log("🔄 Reiniciando aplicativo para aplicar alterações...")
                time.sleep(2)
                restart_cmd = [sys.executable, os.path.abspath(sys.argv[0])] + sys.argv[1:]
                subprocess.run(restart_cmd)
                os._exit(0)
            else:
                self.log("⚠️ Falha ao atualizar. Continuando com versão atual.")
        except urllib.error.URLError:
            self.log("⚠️ Sem conexão com o servidor de atualizações. Usando versão local.")
        except Exception as e:
            self.log("⚠️ Não foi possível verificar atualizações no momento.")
        
        self.after(0, self._enable_ui)

    def _enable_ui(self):
        self.url_entry.configure(state="normal")
        self.analyze_btn.configure(state="normal")

    def reset_ui(self):
        self.url_entry.configure(state="normal")
        self.url_entry.delete(0, "end")
        self.analyze_btn.configure(text="Download", command=self.start_analyze, state="normal")
        
        self.options_frame.pack_forget()
        self.progress_frame.pack_forget()
        
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def start_analyze(self):
        url = self.url_entry.get().strip()
        if not url: return
        
        self.url_entry.configure(state="disabled")
        self.analyze_btn.configure(state="disabled")
        self.options_frame.pack_forget()
        self.progress_frame.pack_forget()
        self.log("="*40)
        
        threading.Thread(target=self._analyze_task, args=(url,), daemon=True).start()

    def _analyze_task(self, url):
        downloader = YouTubeDownloader(log_callback=self.log)
        try:
            self.info = downloader.extract_info(url)
            title = self.info.get('title', 'Video')
            duration = format_time(self.info.get('duration'))
            
            resolutions = {}
            for f in self.info.get('formats', []):
                h = f.get('height')
                if h and f.get('vcodec') != 'none':
                    resolutions[h] = f
                    
            sorted_res = sorted(resolutions.keys(), reverse=True)
            options = []
            for i, h in enumerate(sorted_res, 1):
                ext = resolutions[h].get('ext')
                options.append(f"{h}p ({ext})")
                
            self.resolutions_map = {f"{h}p ({resolutions[h].get('ext')})": h for h in sorted_res}

            def _update_ui():
                self.video_info_label.configure(text=f"🎬 {title}\n⏱ {duration}")
                self.quality_combo.configure(values=options)
                if options: self.quality_combo.set(options[0])
                self.options_frame.pack(pady=10, fill="x")
                self.url_entry.configure(state="normal")
                # Botão principal não reativa até acabar ou até dar Novo Download, 
                # para forçar o fluxo.
                
            self.after(0, _update_ui)
        except Exception as e:
            self.log(f"❌ Erro ao analisar URL: {e}")
            self.after(0, self._enable_ui)

    def start_download(self):
        sel = self.quality_combo.get()
        if sel not in self.resolutions_map: return
        target_h = self.resolutions_map[sel]
        url = self.url_entry.get().strip()
        
        self.url_entry.configure(state="disabled")
        self.analyze_btn.configure(state="disabled")
        self.download_btn.configure(state="disabled")
        self.quality_combo.configure(state="disabled")
        
        self.options_frame.pack_forget()
        self.progress_frame.pack(pady=10, fill="x")
        self.progress_bar.set(0)
        self.progress_label.configure(text="Iniciando...")
        
        threading.Thread(target=self._download_task, args=(url, target_h), daemon=True).start()

    def _download_task(self, url, target_h):
        downloader = YouTubeDownloader(log_callback=self.log, progress_callback=self.set_progress)
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_title = clean_filename(self.info.get('title', 'video'))
            base_path = Config.OUTPUT_DIR / f"{safe_title}_{timestamp}"
            
            final_path = downloader.download_smart(url, target_h, base_path)
            
            self.log(f"\n🎉 Download concluído!\n📂 Salvo em: {final_path}")
            self.set_progress(1.0, "Concluído", "0s")
        except Exception as e:
            self.log(f"❌ Erro fatal: {e}")
            self.set_progress(0, "Erro", "N/A")
            
        def _finish():
            self.url_entry.configure(state="normal")
            self.analyze_btn.configure(text="🔄 Novo Download", command=self.reset_ui, state="normal")
            self.quality_combo.configure(state="normal")
            self.download_btn.configure(state="normal")
        self.after(0, _finish)

if __name__ == "__main__":
    app = App()
    app.mainloop()
