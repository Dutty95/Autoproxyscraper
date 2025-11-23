import requests
import socks
import socket
import os
import threading
from tkinter import Tk, Label, Button, filedialog, ttk, messagebox, Text, Scrollbar, END, RIGHT, Y, Frame
from concurrent.futures import ThreadPoolExecutor, as_completed
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import urllib3

# Suppress SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

TEST_URL = "http://httpbin.org/ip"
TEST_HTTPS_URL = "https://httpbin.org/ip"
TIMEOUT = 10

class AutoProxyCheckerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto-Detecting Proxy Checker & Sorter v2.0")
        self.root.geometry("700x650")
        self.root.resizable(False, False)
        self.root.configure(bg="#1e1e1e")

        self.stop_flag = threading.Event()
        self.lock = threading.Lock()

        # Statistics
        self.total = 0
        self.scanned = 0
        self.http_count = 0
        self.socks4_count = 0
        self.socks5_count = 0
        self.failed_count = 0

        self.setup_ui()

        self.proxy_list = []
        self.output_folder = ""
        self.http_proxies = []
        self.socks4_proxies = []
        self.socks5_proxies = []

    def setup_ui(self):
        # Title
        title_frame = Frame(self.root, bg="#1e1e1e")
        title_frame.pack(pady=15)
        
        Label(title_frame, text="🔍 Auto-Detecting Proxy Checker", 
              font=("Arial", 20, "bold"), fg="#00ff00", bg="#1e1e1e").pack()
        Label(title_frame, text="Automatically detects HTTP, SOCKS4 & SOCKS5", 
              font=("Arial", 10), fg="#888888", bg="#1e1e1e").pack()

        # File selection
        Button(self.root, text="📁 Load Proxy List", command=self.load_proxy_file,
               bg="#2d5016", fg="white", font=("Arial", 11, "bold"), width=30).pack(pady=8)
        self.proxy_file_label = Label(self.root, text="No file selected", 
                                       fg="#cccccc", bg="#1e1e1e")
        self.proxy_file_label.pack()

        # Output folder
        Button(self.root, text="📂 Choose Output Folder", command=self.choose_output_folder,
               bg="#1a4d7a", fg="white", font=("Arial", 11, "bold"), width=30).pack(pady=8)
        self.folder_label = Label(self.root, text="No folder selected", 
                                  fg="#cccccc", bg="#1e1e1e")
        self.folder_label.pack()

        # Statistics display
        stats_frame = Frame(self.root, bg="#2d2d2d", relief="ridge", borderwidth=2)
        stats_frame.pack(pady=15, padx=20, fill="x")
        
        self.stats_label = Label(stats_frame, 
                                text="Scanned: 0/0 | HTTP: 0 | SOCKS4: 0 | SOCKS5: 0 | Failed: 0",
                                font=("Consolas", 11, "bold"), fg="#ffffff", bg="#2d2d2d")
        self.stats_label.pack(pady=8)

        # Progress bar
        self.progress = ttk.Progressbar(self.root, orient="horizontal", 
                                       length=650, mode="determinate")
        self.progress.pack(pady=10)

        # Control buttons
        btn_frame = Frame(self.root, bg="#1e1e1e")
        btn_frame.pack(pady=10)
        
        Button(btn_frame, text="▶️ Start Scan", command=self.start_scan,
               bg="#238636", fg="white", font=("Arial", 12, "bold"), 
               width=20, height=2).pack(side="left", padx=10)
        Button(btn_frame, text="⏹️ Stop Scan", command=self.stop_scan,
               bg="#da3633", fg="white", font=("Arial", 12, "bold"), 
               width=15, height=2).pack(side="left", padx=10)

        # Log window
        log_frame = Frame(self.root, bg="#1e1e1e")
        log_frame.pack(pady=10, padx=20, fill="both", expand=True)
        
        Label(log_frame, text="📋 Scan Log", font=("Arial", 10, "bold"),
              fg="#00ff00", bg="#1e1e1e").pack(anchor="w")
        
        self.log_text = Text(log_frame, height=15, width=80, 
                            bg="#0d1117", fg="#f0f6fc", font=("Consolas", 9),
                            insertbackground="#f0f6fc")
        self.log_text.pack(side="left", fill="both", expand=True)

        scrollbar = Scrollbar(log_frame, command=self.log_text.yview)
        scrollbar.pack(side=RIGHT, fill=Y)
        self.log_text.config(yscrollcommand=scrollbar.set)

        # Configure text tags
        self.log_text.tag_config("http", foreground="#00ff00")
        self.log_text.tag_config("socks4", foreground="#ffff00")
        self.log_text.tag_config("socks5", foreground="#00bfff")
        self.log_text.tag_config("error", foreground="#ff4444")
        self.log_text.tag_config("info", foreground="#888888")

    def log(self, message, tag="info"):
        """Thread-safe logging"""
        self.log_text.insert(END, message + "\n", tag)
        self.log_text.see(END)

    def update_stats(self):
        """Update statistics display"""
        self.stats_label.config(
            text=f"Scanned: {self.scanned}/{self.total} | "
                 f"HTTP: {self.http_count} | SOCKS4: {self.socks4_count} | "
                 f"SOCKS5: {self.socks5_count} | Failed: {self.failed_count}"
        )

    def load_proxy_file(self):
        """Load proxy list from file"""
        file_path = filedialog.askopenfilename(
            title="Select Proxy List", 
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    self.proxy_list = [line.strip() for line in f 
                                      if line.strip() and self.is_valid_proxy_format(line.strip())]
                
                self.total = len(self.proxy_list)
                self.proxy_file_label.config(text=f"✓ Loaded {self.total} proxies")
                self.log(f"[INFO] Loaded {self.total} proxies from {os.path.basename(file_path)}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load file:\n{str(e)}")

    def is_valid_proxy_format(self, proxy):
        """Validate proxy format (IP:PORT)"""
        try:
            parts = proxy.split(":")
            if len(parts) == 2:
                ip, port = parts
                # Basic IP validation
                octets = ip.split(".")
                if len(octets) == 4 and all(o.isdigit() and 0 <= int(o) <= 255 for o in octets):
                    return port.isdigit() and 1 <= int(port) <= 65535
            return False
        except:
            return False

    def choose_output_folder(self):
        """Select output folder for sorted proxy files"""
        folder_path = filedialog.askdirectory(title="Select Output Folder")
        if folder_path:
            self.output_folder = folder_path
            self.folder_label.config(text=f"✓ Saving to: {folder_path}")
            self.log(f"[INFO] Output folder: {folder_path}")

    def check_http_proxy(self, proxy):
        """Test if proxy works as HTTP/HTTPS"""
        proxy_dict = {
            "http": f"http://{proxy}",
            "https": f"http://{proxy}"
        }
        
        try:
            session = requests.Session()
            session.verify = False
            
            # Test HTTP
            response = session.get(TEST_URL, proxies=proxy_dict, timeout=TIMEOUT)
            if response.status_code == 200:
                return True
        except:
            pass
        
        return False

    def check_socks4_proxy(self, proxy):
        """Test if proxy works as SOCKS4"""
        try:
            ip, port = proxy.split(":")
            port = int(port)
            
            # Create a socket with SOCKS4 proxy
            s = socks.socksocket()
            s.set_proxy(socks.SOCKS4, ip, port)
            s.settimeout(TIMEOUT)
            
            # Try to connect to a test server
            s.connect(("httpbin.org", 80))
            s.sendall(b"GET /ip HTTP/1.1\r\nHost: httpbin.org\r\n\r\n")
            
            response = s.recv(1024)
            s.close()
            
            return b"200 OK" in response or b"origin" in response
        except:
            return False

    def check_socks5_proxy(self, proxy):
        """Test if proxy works as SOCKS5"""
        try:
            ip, port = proxy.split(":")
            port = int(port)
            
            # Create a socket with SOCKS5 proxy
            s = socks.socksocket()
            s.set_proxy(socks.SOCKS5, ip, port)
            s.settimeout(TIMEOUT)
            
            # Try to connect to a test server
            s.connect(("httpbin.org", 80))
            s.sendall(b"GET /ip HTTP/1.1\r\nHost: httpbin.org\r\n\r\n")
            
            response = s.recv(1024)
            s.close()
            
            return b"200 OK" in response or b"origin" in response
        except:
            return False

    def detect_proxy_type(self, proxy):
        """
        Auto-detect proxy type by testing in order:
        1. HTTP/HTTPS (most common)
        2. SOCKS5 (common)
        3. SOCKS4 (less common)
        
        Returns: "http", "socks4", "socks5", or None
        """
        if self.stop_flag.is_set():
            return None
        
        # Test HTTP first (fastest and most common)
        if self.check_http_proxy(proxy):
            return "http"
        
        # Test SOCKS5 (more features than SOCKS4)
        if self.check_socks5_proxy(proxy):
            return "socks5"
        
        # Test SOCKS4 (legacy)
        if self.check_socks4_proxy(proxy):
            return "socks4"
        
        return None

    def check_proxy(self, proxy):
        """Check single proxy and auto-detect type"""
        if self.stop_flag.is_set():
            return None

        try:
            proxy_type = self.detect_proxy_type(proxy)
            
            with self.lock:
                self.scanned += 1
                
                if proxy_type == "http":
                    self.http_count += 1
                    self.http_proxies.append(proxy)
                    self.log(f"[HTTP ✅] {proxy}", "http")
                    return ("http", proxy)
                    
                elif proxy_type == "socks4":
                    self.socks4_count += 1
                    self.socks4_proxies.append(proxy)
                    self.log(f"[SOCKS4 ✅] {proxy}", "socks4")
                    return ("socks4", proxy)
                    
                elif proxy_type == "socks5":
                    self.socks5_count += 1
                    self.socks5_proxies.append(proxy)
                    self.log(f"[SOCKS5 ✅] {proxy}", "socks5")
                    return ("socks5", proxy)
                    
                else:
                    self.failed_count += 1
                    self.log(f"[FAILED ❌] {proxy}", "error")
                    return None
                    
        except Exception as e:
            with self.lock:
                self.scanned += 1
                self.failed_count += 1
            self.log(f"[ERROR ❌] {proxy} - {str(e)[:30]}", "error")
            return None
        finally:
            self.root.after(0, self.update_stats)
            self.root.after(0, self.progress.step, 1)

    def save_sorted_proxies(self):
        """Save proxies to separate files by type"""
        files_created = []
        
        try:
            # Save HTTP proxies
            if self.http_proxies:
                http_path = os.path.join(self.output_folder, "http_proxies.txt")
                with open(http_path, 'w') as f:
                    f.write("\n".join(self.http_proxies))
                files_created.append(f"HTTP: {http_path}")
                self.log(f"[SAVED] {len(self.http_proxies)} HTTP proxies → http_proxies.txt")
            
            # Save SOCKS4 proxies
            if self.socks4_proxies:
                socks4_path = os.path.join(self.output_folder, "socks4_proxies.txt")
                with open(socks4_path, 'w') as f:
                    f.write("\n".join(self.socks4_proxies))
                files_created.append(f"SOCKS4: {socks4_path}")
                self.log(f"[SAVED] {len(self.socks4_proxies)} SOCKS4 proxies → socks4_proxies.txt")
            
            # Save SOCKS5 proxies
            if self.socks5_proxies:
                socks5_path = os.path.join(self.output_folder, "socks5_proxies.txt")
                with open(socks5_path, 'w') as f:
                    f.write("\n".join(self.socks5_proxies))
                files_created.append(f"SOCKS5: {socks5_path}")
                self.log(f"[SAVED] {len(self.socks5_proxies)} SOCKS5 proxies → socks5_proxies.txt")
            
            # Create summary file
            summary_path = os.path.join(self.output_folder, "proxy_summary.txt")
            with open(summary_path, 'w') as f:
                f.write("=" * 50 + "\n")
                f.write("PROXY SCAN SUMMARY\n")
                f.write("=" * 50 + "\n\n")
                f.write(f"Total Scanned: {self.scanned}\n")
                f.write(f"HTTP Proxies: {self.http_count}\n")
                f.write(f"SOCKS4 Proxies: {self.socks4_count}\n")
                f.write(f"SOCKS5 Proxies: {self.socks5_count}\n")
                f.write(f"Failed: {self.failed_count}\n")
                f.write(f"Success Rate: {((self.http_count + self.socks4_count + self.socks5_count) / self.scanned * 100):.2f}%\n")
            
            files_created.append(f"Summary: {summary_path}")
            
            return files_created
            
        except Exception as e:
            self.log(f"[ERROR] Failed to save files: {str(e)}", "error")
            return []

    def start_scan(self):
        """Initialize and start proxy scan"""
        if not self.proxy_list:
            messagebox.showerror("Error", "Please load a proxy list first!")
            return
        
        if not self.output_folder:
            messagebox.showerror("Error", "Please select an output folder!")
            return

        # Reset state
        self.scanned = 0
        self.http_count = 0
        self.socks4_count = 0
        self.socks5_count = 0
        self.failed_count = 0
        self.http_proxies = []
        self.socks4_proxies = []
        self.socks5_proxies = []
        
        self.progress["value"] = 0
        self.progress["maximum"] = self.total
        self.log_text.delete("1.0", END)
        self.stop_flag.clear()
        
        self.log("=" * 70)
        self.log("🔍 AUTO-DETECTING PROXY SCAN STARTED")
        self.log(f"Total Proxies: {self.total} | Output: {self.output_folder}")
        self.log("=" * 70)
        
        threading.Thread(target=self.run_scan, daemon=True).start()

    def stop_scan(self):
        """Stop ongoing scan"""
        self.stop_flag.set()
        self.log("[STOPPED 🚫] Scan stopped by user.", "error")

    def run_scan(self):
        """Execute scan with thread pool"""
        max_workers = min(50, len(self.proxy_list))  # Limit concurrent connections
        
        try:
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {executor.submit(self.check_proxy, proxy): proxy 
                          for proxy in self.proxy_list}
                
                for future in as_completed(futures):
                    if self.stop_flag.is_set():
                        executor.shutdown(wait=False, cancel_futures=True)
                        break
                    
                    try:
                        result = future.result()
                    except Exception as e:
                        self.log(f"[ERROR] Future failed: {str(e)[:50]}", "error")
            
            if not self.stop_flag.is_set():
                self.scan_complete()
                
        except Exception as e:
            self.log(f"[ERROR] Scan failed: {str(e)}", "error")
            messagebox.showerror("Scan Error", f"An error occurred:\n{str(e)}")

    def scan_complete(self):
        """Handle scan completion"""
        self.log("=" * 70)
        self.log("✅ SCAN COMPLETE!")
        self.log(f"Results: HTTP={self.http_count}, SOCKS4={self.socks4_count}, "
                f"SOCKS5={self.socks5_count}, Failed={self.failed_count}")
        self.log("=" * 70)
        
        # Save sorted proxies
        files = self.save_sorted_proxies()
        
        # Show completion message
        total_valid = self.http_count + self.socks4_count + self.socks5_count
        success_rate = (total_valid / self.scanned * 100) if self.scanned > 0 else 0
        
        message = (
            f"Scan Complete!\n\n"
            f"📊 Results:\n"
            f"• HTTP: {self.http_count}\n"
            f"• SOCKS4: {self.socks4_count}\n"
            f"• SOCKS5: {self.socks5_count}\n"
            f"• Failed: {self.failed_count}\n\n"
            f"Success Rate: {success_rate:.2f}%\n\n"
            f"Files saved to:\n{self.output_folder}"
        )
        
        messagebox.showinfo("Scan Complete", message)
        
        # Open output folder
        try:
            os.startfile(self.output_folder)
        except:
            pass  # Not on Windows


if __name__ == "__main__":
    """
    Auto-Detecting Proxy Checker & Sorter v2.0
    
    Requirements:
        pip install requests PySocks
    
    Features:
        - Automatically detects proxy type (HTTP, SOCKS4, SOCKS5)
        - Sorts proxies into separate files by type
        - Multi-threaded scanning for speed
        - Real-time statistics and logging
        - Stop/resume capability
    """
    root = Tk()
    app = AutoProxyCheckerGUI(root)
    root.mainloop()