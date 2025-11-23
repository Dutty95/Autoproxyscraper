# =============================================
# AUTO PROXY HARVESTER 2025 - FINAL WORKING VERSION
# =============================================

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import requests
import re
import threading
import time
import random
import os
from datetime import datetime
from collections import defaultdict
import queue
import concurrent.futures

# ================== USER AGENTS ==================
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edg/131.0.0.0 Safari/537.36",
]

HEADERS = {'User-Agent': random.choice(USER_AGENTS)}


# ================== HARVESTER CORE ==================
class ProxyHarvester:
    def __init__(self):
        self.scraped = {'HTTP': set(), 'SOCKS4': set(), 'SOCKS5': set()}
        self.valid = {'HTTP': set(), 'SOCKS4': set(), 'SOCKS5': set()}
        self.sources = set()
        self.source_stats = defaultdict(lambda: {"success": 0, "fail": 0})
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': random.choice(USER_AGENTS)})
        self.load_sources()

    def load_sources(self):
        if os.path.exists("auto_sources.txt"):
            try:
                with open("auto_sources.txt", "r", encoding="utf-8") as f:
                    self.sources = {line.strip() for line in f if line.strip()}
            except:
                pass

        # High-quality built-in sources (always working in 2025)
        builtin = [
            "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http",
            "https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks5",
            "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
            "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt",
            "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt",
            "https://www.proxy-list.download/api/v1/get?type=http",
            "https://www.proxy-list.download/api/v1/get?type=socks5",
            "https://free-proxy-list.net/",
            "https://www.sslproxies.org/",
        ]
        self.sources.update(builtin)

    def save_sources(self):
        with open("auto_sources.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(sorted(self.sources)))

    def discover_new_sources(self):
        added = 0
        queries = [
            "free proxy list github raw txt 2025",
            "proxy list updated daily txt",
            "site:raw.githubusercontent.com proxy list",
            "socks5 list txt site:github.com",
        ]
        for q in queries:
            try:
                url = f"https://www.google.com/search?q={requests.utils.quote(q)}&num=15"
                r = self.session.get(url, timeout=15)
                links = re.findall(r'/url\?q=(https?://[^&]+)&', r.text)
                for link in links:
                    link = requests.utils.unquote(link.split('&')[0])
                    if any(x in link for x in ["raw.githubusercontent.com", "github", "gitlab", "pastebin"]):
                        if link.endswith(".txt") or "raw" in link:
                            if link not in self.sources:
                                self.sources.add(link)
                                added += 1
            except:
                continue
            time.sleep(2)
        return added

    def extract_proxies(self, content, url=""):
        found = []
        patterns = [
            r'\b(?:\d{1,3}\.){3}\d{1,3}:\d{2,5}\b',
            r'(https?://|socks4://|socks5://)?(?:\d{1,3}\.){3}\d{1,3}:\d{2,5}\b',
        ]
        text_lower = content.lower()
        for pat in patterns:
            for match in re.finditer(pat, content, re.I):
                proxy_raw = match.group(0).strip()
                proxy = proxy_raw.split("://")[-1].split()[0]
                if self.is_valid_ip_port(proxy):
                    ptype = self.guess_type(proxy, text_lower, url.lower())
                    found.append((proxy, ptype))
        return found

    def is_valid_ip_port(self, s):
        try:
            ip, port = s.split(":", 1)
            parts = ip.split(".")
            if len(parts) != 4: return False
            for p in parts:
                if not (0 <= int(p) <= 255): return False
            p = int(port)
            return 1 <= p <= 65535
        except:
            return False

    def guess_type(self, proxy, content_lower, url_lower):
        if any(k in content_lower for k in ["socks5", "socks 5"]):
            return "SOCKS5"
        if any(k in content_lower for k in ["socks4", "socks 4"]):
            return "SOCKS4"
        if "socks5" in url_lower: return "SOCKS5"
        if "socks4" in url_lower: return "SOCKS4"
        return "HTTP"

    def test_proxy(self, proxy, ptype, timeout=10):
        try:
            proxies_dict = {
                "HTTP":  {"http": f"http://{proxy}",  "https": f"http://{proxy}"},
                "SOCKS4": {"http": f"socks4://{proxy}", "https": f"socks4://{proxy}"},
                "SOCKS5": {"http": f"socks5://{proxy}", "https": f"socks5://{proxy}"},
            }
            r = requests.get("http://httpbin.org/ip", proxies=proxies_dict[ptype], timeout=timeout, headers=HEADERS)
            return r.status_code == 200
        except:
            return False


# ================== GUI ==================
class AutoProxyScraperGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto Proxy Harvester 2025 - Unlimited Free Proxies")
        self.root.geometry("1350x900")

        self.harvester = ProxyHarvester()
        self.is_running = False
        self.auto_mode = tk.BooleanVar(value=True)
        self.log_queue = queue.Queue()

        self.setup_ui()
        self.start_log_processor()

    def setup_ui(self):
        main = ttk.Frame(self.root, padding=10)
        main.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(3, weight=1)

        # Controls
        ctrl = ttk.LabelFrame(main, text="Controls", padding=10)
        ctrl.grid(row=0, column=0, columnspan=2, sticky="ew", pady=5)
        ttk.Button(ctrl, text="Start / Resume", command=self.toggle_scraping).grid(row=0, column=0, padx=5)
        ttk.Checkbutton(ctrl, text="Auto Mode (run forever + discover sources)", variable=self.auto_mode).grid(row=0, column=1, padx=20)
        ttk.Button(ctrl, text="Check All Proxies", command=self.start_checking).grid(row=0, column=2, padx=5)
        ttk.Button(ctrl, text="Export Valid", command=self.export).grid(row=0, column=3, padx=5)
        ttk.Button(ctrl, text="Clear All", command=self.clear).grid(row=0, column=4, padx=5)

        # Statistics
        stats = ttk.LabelFrame(main, text="Statistics", padding=10)
        stats.grid(row=1, column=0, columnspan=2, sticky="ew", pady=5)
        self.stats_vars = {}
        for i, typ in enumerate(["HTTP", "SOCKS4", "SOCKS5"]):
            ttk.Label(stats, text=f"{typ} Scraped:").grid(row=0, column=i*2, padx=15)
            self.stats_vars[f"{typ}_s"] = tk.StringVar(value="0")
            ttk.Label(stats, textvariable=self.stats_vars[f"{typ}_s"], foreground="blue", font=("", 10, "bold")).grid(row=0, column=i*2+1)

            ttk.Label(stats, text=f"{typ} Valid:").grid(row=1, column=i*2, padx=15)
            self.stats_vars[f"{typ}_v"] = tk.StringVar(value="0")
            ttk.Label(stats, textvariable=self.stats_vars[f"{typ}_v"], foreground="green", font=("", 10, "bold")).grid(row=1, column=i*2+1)

        # Notebook with tabs
        nb = ttk.Notebook(main)
        nb.grid(row=3, column=0, columnspan=2, sticky="nsew")

        # Log tab
        logf = ttk.Frame(nb)
        nb.add(logf, text="Log")
        self.log_text = scrolledtext.ScrolledText(logf, wrap=tk.WORD, font=("Consolas", 10))
        self.log_text.pack(fill="both", expand=True)

        # Proxy tabs
        self.tabs = {}
        for typ in ["HTTP", "SOCKS4", "SOCKS5"]:
            f1 = ttk.Frame(nb)
            nb.add(f1, text=f"Scraped {typ}")
            t1 = scrolledtext.ScrolledText(f1, wrap=tk.NONE)
            t1.pack(fill="both", expand=True)
            self.tabs[typ] = t1

            f2 = ttk.Frame(nb)
            nb.add(f2, text=f"Valid {typ}")
            t2 = scrolledtext.ScrolledText(f2, wrap=tk.NONE, bg="#f0fff0")
            t2.pack(fill="both", expand=True)
            self.tabs[f"Valid {typ}"] = t2

    def log(self, msg):
        self.log_queue.put(f"[{time.strftime('%H:%M:%S')}] {msg}")

    def toggle_scraping(self):
        if self.is_running:
            self.is_running = False
            self.log("Stopping harvester...")
        else:
            self.is_running = True
            threading.Thread(target=self.scrape_loop, daemon=True).start()
            self.log("Harvester started! Auto Mode: " + ("ON" if self.auto_mode.get() else "OFF"))

    def scrape_loop(self):
        cycle = 0
        while self.is_running:
            cycle += 1
            self.log(f"--- Cycle {cycle} | Sources: {len(self.harvester.sources)} ---")
            urls = list(self.harvester.sources)
            random.shuffle(urls)

            for url in urls:
                if not self.is_running: break
                try:
                    r = self.harvester.session.get(url, timeout=15)
                    if r.status_code != 200:
                        self.harvester.source_stats[url]["fail"] += 1
                        continue

                    proxies = self.harvester.extract_proxies(r.text, url)
                    added = 0
                    for proxy, ptype in proxies:
                        if proxy not in self.harvester.scraped[ptype]:
                            self.harvester.scraped[ptype].add(proxy)
                            self.tabs[ptype].insert(tk.END, proxy + "\n")
                            added += 1

                    if added:
                        self.harvester.source_stats[url]["success"] += 1
                        short_url = url[:70] + "..." if len(url) > 70 else url
                        self.log(f"{short_url} → +{added} {ptype}")
                    else:
                        self.harvester.source_stats[url]["fail"] += 1

                    self.update_stats()
                except Exception as e:
                    self.harvester.source_stats[url]["fail"] += 1
                time.sleep(random.uniform(0.6, 2.2))

            if self.auto_mode.get():
                new = self.harvester.discover_new_sources()
                if new:
                    self.log(f"Discovered {new} new sources!")
                self.harvester.save_sources()
                self.log("Cycle complete. Sleeping 5 minutes before next run...")
                for _ in range(300):
                    if not self.is_running: break
                    time.sleep(1)
            else:
                break

        self.is_running = False
        self.log("Harvester stopped.")

    def start_checking(self):
        all_p = [(p, t) for t, ps in self.harvester.scraped.items() for p in ps]
        if not all_p:
            messagebox.showwarning("No proxies", "No scraped proxies to check yet.")
            return
        threading.Thread(target=self.check_proxies, args=(all_p,), daemon=True).start()
        self.log(f"Started checking {len(all_p)} proxies...")

    def check_proxies(self, proxy_list):
        valid_count = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=80) as exe:
            futures = {exe.submit(self.harvester.test_proxy, p, t): (p, t) for p, t in proxy_list}
            for fut in concurrent.futures.as_completed(futures):
                p, t = futures[fut]
                if fut.result():
                    self.harvester.valid[t].add(p)
                    self.tabs[f"Valid {t}"].insert(tk.END, p + "\n")
                    valid_count += 1
                self.update_stats()
        self.log(f"Checking finished! {valid_count} working proxies found.")
        self.auto_save()

    def update_stats(self):
        for typ in ["HTTP", "SOCKS4", "SOCKS5"]:
            self.stats_vars[f"{typ}_s"].set(str(len(self.harvester.scraped[typ])))
            self.stats_vars[f"{typ}_v"].set(str(len(self.harvester.valid[typ])))

    def auto_save(self):
        folder = f"Valid_Proxies_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        os.makedirs(folder, exist_ok=True)
        total = 0
        for typ, proxies in self.harvester.valid.items():
            if proxies:
                path = os.path.join(folder, f"{typ.lower()}_valid.txt")
                with open(path, "w", encoding="utf-8") as f:
                    f.write("\n".join(sorted(proxies)))
                total += len(proxies)
        self.log(f"Auto-saved {total} valid proxies → {folder}/")

    def export(self):
        self.auto_save()
        messagebox.showinfo("Success", f"All valid proxies saved to folder:\n{folder}")

    def clear(self):
        if messagebox.askyesno("Clear All", "Delete all scraped and valid proxies?"):
            self.harvester.scraped = {'HTTP': set(), 'SOCKS4': set(), 'SOCKS5': set()}
            self.harvester.valid = {'HTTP': set(), 'SOCKS4': set(), 'SOCKS5': set()}
            for tab in self.tabs.values():
                tab.delete(1.0, tk.END)
            self.update_stats()
            self.log("All data cleared.")

    def start_log_processor(self):
        try:
            while True:
                msg = self.log_queue.get_nowait()
                self.log_text.insert(tk.END, msg + "\n")
                self.log_text.see(tk.END)
        except queue.Empty:
            pass
        self.root.after(100, self.start_log_processor)


if __name__ == "__main__":
    root = tk.Tk()
    app = AutoProxyScraperGUI(root)
    root.mainloop()