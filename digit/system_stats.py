import psutil
import platform
import cpuinfo
import threading
import time
import csv
import os
import datetime

try:
    import GPUtil
except ImportError:
    GPUtil = None

class SystemMonitor:
    def __init__(self):
        self.last_net_io = psutil.net_io_counters()
        self.last_time = time.time()
        self.upload_speed = 0
        self.download_speed = 0
        
        self.gpu_count = 0
        # Logging
        self.logging_enabled = False
        self.log_file = "system_history.csv"
        self.last_log_time = 0
        self.specs = {} # Filled by the thread, because finding out takes seconds
        
        # Start background thread for network speed calculation
        self.running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()

    def _init_csv(self):
        if not os.path.exists(self.log_file):
            headers = ["Timestamp", "CPU_Usage", "CPU_Temp", "RAM_Usage"]
            
            # Dynamically add headers for each detected GPU
            if self.gpu_count > 0:
                for i in range(self.gpu_count):
                    headers.extend([f"GPU_{i}_Load", f"GPU_{i}_Temp", f"GPU_{i}_Mem"])
            
            with open(self.log_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(headers)

    def set_logging(self, enabled):
        self.logging_enabled = enabled
        print(f"System Logging set to: {enabled}")

    def _get_static_specs(self):
        info = {}
        try:
            info['os'] = f"{platform.system()} {platform.release()}"
            info['cpu_model'] = cpuinfo.get_cpu_info().get('brand_raw', 'Unknown CPU')
            info['arch'] = platform.machine()
            
            mem = psutil.virtual_memory()
            info['ram_total'] = f"{mem.total / (1024**3):.1f} GB"
            
            # GPU Specs
            gpus = []
            if GPUtil:
                try:
                    gpus = [gpu.name for gpu in GPUtil.getGPUs()]
                except: pass
            info['gpus'] = gpus if gpus else ["Unknown/Integrated GPU"]
            
        except Exception as e:
            print(f"Error getting specs: {e}")
            info['error'] = str(e)
        return info

    def _look_at_hardware(self):
        # GPU Detection (Detect count for CSV headers)
        if GPUtil:
            try:
                self.gpu_count = len(GPUtil.getGPUs())
            except: pass
        self.specs = self._get_static_specs()
        try:
            self._init_csv()
        except OSError as e:
            print(f"System Log Error: {e}")

    def _monitor_loop(self):
        self._look_at_hardware()
        while self.running:
            time.sleep(1)
            try:
                current_net = psutil.net_io_counters()
                current_time = time.time()
                
                elapsed = current_time - self.last_time
                if elapsed > 0:
                    sent = current_net.bytes_sent - self.last_net_io.bytes_sent
                    recv = current_net.bytes_recv - self.last_net_io.bytes_recv
                    
                    self.upload_speed = sent / elapsed
                    self.download_speed = recv / elapsed
                
                self.last_net_io = current_net
                self.last_time = current_time
                
                # --- LOGGING ---
                if self.logging_enabled and (current_time - self.last_log_time > 5):
                    self.last_log_time = current_time
                    self._log_stats()
                    
            except Exception as e:
                # print(f"Monitor Error: {e}") # Silenced to avoid spam
                pass

    def _log_stats(self):
        try:
            stats = self.get_live_stats()
            row = [
                datetime.datetime.now().isoformat(),
                stats.get('cpu_usage', '0%').replace('%', ''),
                stats.get('temp_cpu', 'N/A').replace('°C', ''),
                stats.get('ram_used', '0%').replace('%', '')
            ]
            
            # Dynamically log for each GPU detected at start
            if self.gpu_count > 0:
                for i in range(self.gpu_count):
                    # Get specific GPU stats
                    row.append(stats.get(f'gpu_{i}_load', '0%').replace('%', ''))
                    row.append(stats.get(f'gpu_{i}_temp', '0').replace('°C', ''))
                    row.append(stats.get(f'gpu_{i}_mem', '0').replace('MB', '')) # Simple clean
            
            with open(self.log_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(row)
        except:
            pass

    def get_live_stats(self):
        stats = {}
        
        # CPU
        stats['cpu_usage'] = f"{psutil.cpu_percent()}%"
        try:
            freq = psutil.cpu_freq()
            if freq:
                stats['cpu_freq'] = f"{freq.current:.0f}MHz"
        except: pass
        
        # Memory
        mem = psutil.virtual_memory()
        stats['ram_used'] = f"{mem.percent}%"
        stats['ram_free'] = f"{mem.available / (1024**3):.1f} GB"
        
        # Disk
        disk = psutil.disk_usage('/')
        stats['disk_used'] = f"{disk.percent}%"
        stats['disk_free'] = f"{disk.free / (1024**3):.1f} GB"
        
        # Network
        stats['net_down'] = f"{self.download_speed / 1024:.1f} KB/s"
        stats['net_up'] = f"{self.upload_speed / 1024:.1f} KB/s"
        
        # Sensors (Temps & Battery)
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                # Try to find a common CPU package temp
                for name, entries in temps.items():
                    if 'cpu' in name.lower() or 'core' in name.lower() or 'package' in name.lower():
                        stats['temp_cpu'] = f"{entries[0].current}°C"
                        break
        except: pass

        # Battery
        try:
            batt = psutil.sensors_battery()
            if batt:
                stats['battery'] = f"{batt.percent}% ({'Charging' if batt.power_plugged else 'Discharging'})"
        except: pass

        # GPU (NVIDIA)
        if GPUtil:
            try:
                gpus = GPUtil.getGPUs()
                for i, gpu in enumerate(gpus):
                    stats[f'gpu_{i}_load'] = f"{gpu.load*100:.0f}%"
                    stats[f'gpu_{i}_mem'] = f"{gpu.memoryUsed}MB / {gpu.memoryTotal}MB"
                    stats[f'gpu_{i}_temp'] = f"{gpu.temperature}°C"
            except: pass
            
        return stats

    def get_ai_context_string(self):
        """Formatted string for the LLM"""
        live = self.get_live_stats()
        
        text = "SYSTEM STATUS:\n"
        text += f"OS: {self.specs.get('os')}\n"
        text += f"CPU: {self.specs.get('cpu_model')} | Usage: {live.get('cpu_usage')}"
        if 'temp_cpu' in live: text += f" | Temp: {live['temp_cpu']}"
        text += "\n"
        
        text += f"RAM: {live.get('ram_used')} used of {self.specs.get('ram_total')}\n"
        
        gpus = self.specs.get('gpus', [])
        for i, gpu_name in enumerate(gpus):
            text += f"GPU {i}: {gpu_name}"
            if f'gpu_{i}_load' in live:
                text += f" | Load: {live[f'gpu_{i}_load']} | Temp: {live.get(f'gpu_{i}_temp', 'N/A')}"
            text += "\n"
            
        text += f"Network: ↓ {live.get('net_down')} | ↑ {live.get('net_up')}\n"
        if 'battery' in live: text += f"Battery: {live['battery']}\n"
        
        return text

if __name__ == "__main__":
    # Test it
    mon = SystemMonitor()
    time.sleep(2) # Let net calc run
    print(mon.get_ai_context_string())