import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import math
import csv
from collections import deque

# ============= Algorithms (same as before, shortened explanations) ===================

def insert_context_switch(schedule, cs_time):
    if cs_time <= 0:
        return schedule
    new = []
    prev = None
    for pid, s, e in schedule:
        if prev is not None and pid != prev:
            cs_start = new[-1][2]
            cs_end = cs_start + cs_time
            new.append(("CS", cs_start, cs_end))
            s += cs_time
            e += cs_time
        new.append((pid, s, e))
        prev = pid
    return new

def finalize_schedule(schedule, processes):
    completion = {}
    for pid, s, e in schedule:
        if pid != "CS":
            completion[pid] = e
    stats = {}
    for p in processes:
        pid = p["pid"]
        if pid in completion:
            ct = completion[pid]
            tat = ct - p["arrival"]
            wt = tat - p["burst"]
            stats[pid] = {"WT": wt, "TAT": tat, "CT": ct}
    return stats

def fcfs_scheduler(processes, cs):
    ps = sorted(processes, key=lambda x: x["arrival"])
    t, sch = 0, []
    for p in ps:
        t = max(t, p["arrival"])
        sch.append((p["pid"], t, t + p["burst"]))
        t += p["burst"]
    return insert_context_switch(sch, cs), finalize_schedule(sch, processes)

def sjf_nonpreemptive(processes, cs):
    ps = [p.copy() for p in processes]
    done, t, sch = set(), 0, []
    while len(done) < len(ps):
        ready = [p for p in ps if p["arrival"] <= t and p["pid"] not in done]
        if not ready:
            t = min(p["arrival"] for p in ps if p["pid"] not in done)
            continue
        p = min(ready, key=lambda x: x["burst"])
        sch.append((p["pid"], t, t + p["burst"]))
        t += p["burst"]
        done.add(p["pid"])
    return insert_context_switch(sch, cs), finalize_schedule(sch, processes)

def srtf_preemptive(processes, cs):
    procs = {p["pid"]: {"arrival": p["arrival"], "remaining": p["burst"]} for p in processes}
    total = sum(p["burst"] for p in processes)
    sch, t, done = [], 0, 0
    while done < total:
        ready = [pid for pid, pr in procs.items() if pr["arrival"] <= t and pr["remaining"] > 0]
        if not ready:
            t += 1
            continue
        pid = min(ready, key=lambda x: procs[x]["remaining"])
        start = t
        t += 1
        procs[pid]["remaining"] -= 1
        done += 1
        if sch and sch[-1][0] == pid:
            sch[-1] = (pid, sch[-1][1], t)
        else:
            sch.append((pid, start, t))
    return insert_context_switch(sch, cs), finalize_schedule(sch, processes)

def priority_nonpreemptive(processes, cs):
    ps = [p.copy() for p in processes]
    done, t, sch = set(), 0, []
    while len(done) < len(ps):
        ready = [p for p in ps if p["arrival"] <= t and p["pid"] not in done]
        if not ready:
            t = min(p["arrival"] for p in ps if p["pid"] not in done)
            continue
        p = min(ready, key=lambda x: x["priority"])
        sch.append((p["pid"], t, t + p["burst"]))
        t += p["burst"]
        done.add(p["pid"])
    return insert_context_switch(sch, cs), finalize_schedule(sch, processes)

def priority_preemptive(processes, cs):
    procs = {p["pid"]: {"arrival": p["arrival"], "remaining": p["burst"], "priority": p["priority"]} for p in processes}
    total = sum(p["burst"] for p in processes)
    sch, t, done = [], 0, 0
    while done < total:
        ready = [pid for pid, pr in procs.items() if pr["arrival"] <= t and pr["remaining"] > 0]
        if not ready:
            t += 1
            continue
        pid = min(ready, key=lambda x: procs[x]["priority"])
        start = t
        t += 1
        procs[pid]["remaining"] -= 1
        done += 1
        if sch and sch[-1][0] == pid:
            sch[-1] = (pid, sch[-1][1], t)
        else:
            sch.append((pid, start, t))
    return insert_context_switch(sch, cs), finalize_schedule(sch, processes)

def round_robin(processes, q, cs):
    procs = {p["pid"]: {"arrival": p["arrival"], "remaining": p["burst"]} for p in processes}
    arrivals = {}
    for p in processes:
        arrivals.setdefault(p["arrival"], []).append(p["pid"])
    t, total = 0, sum(p["burst"] for p in processes)
    sch, Q = [], deque()
    done = 0
    while done < total:
        if t in arrivals:
            for pid in arrivals[t]:
                Q.append(pid)
        if not Q:
            t += 1
            continue
        pid = Q.popleft()
        run = min(q, procs[pid]["remaining"])
        sch.append((pid, t, t + run))
        procs[pid]["remaining"] -= run
        done += run
        for tt in range(t + 1, t + run + 1):
            if tt in arrivals:
                for np in arrivals[tt]:
                    Q.append(np)
        t += run
        if procs[pid]["remaining"] > 0:
            Q.append(pid)
    return insert_context_switch(sch, cs), finalize_schedule(sch, processes)

# ============= Scrollable Frame Helper ===================

class ScrollableFrame(ttk.Frame):
    """A scrollable frame that supports both X and Y scrolling."""
    def __init__(self, container, *args, **kwargs):
        super().__init__(container, *args, **kwargs)
        canvas = tk.Canvas(self)
        vsb = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=canvas.xview)
        self.scrollable_frame = ttk.Frame(canvas)

        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(
                scrollregion=canvas.bbox("all")
            )
        )

        canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        canvas.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.canvas = canvas

# ============= UI CLASS ===================

class SchedulerApp:
    def __init__(self, root):
        self.root = root
        root.title("OS Scheduling Visualizer (Scrollable)")
        self.processes = []
        self.next_pid = 1

        sf = ScrollableFrame(root)
        sf.pack(fill="both", expand=True)
        main = sf.scrollable_frame

        # Process Input
        ttk.Label(main, text="Add Process", font=("Segoe UI", 12, "bold")).grid(row=0, column=0, columnspan=5, pady=5)
        ttk.Label(main, text="Arrival").grid(row=1, column=0)
        ttk.Label(main, text="Burst").grid(row=1, column=1)
        ttk.Label(main, text="Priority").grid(row=1, column=2)
        self.arr = ttk.Entry(main, width=8)
        self.bur = ttk.Entry(main, width=8)
        self.pri = ttk.Entry(main, width=8)
        self.arr.insert(0, "0")
        self.bur.insert(0, "5")
        self.pri.insert(0, "0")
        self.arr.grid(row=2, column=0)
        self.bur.grid(row=2, column=1)
        self.pri.grid(row=2, column=2)
        ttk.Button(main, text="Add", command=self.add_proc).grid(row=2, column=3)

        self.tree = ttk.Treeview(main, columns=("PID","Arrival","Burst","Priority"), show="headings", height=6)
        for c in ("PID","Arrival","Burst","Priority"):
            self.tree.heading(c, text=c)
        self.tree.grid(row=3, column=0, columnspan=5, pady=5)
        ttk.Button(main, text="Remove Selected", command=self.remove_proc).grid(row=4, column=0, columnspan=2, sticky="ew")
        ttk.Button(main, text="Clear", command=self.clear_all).grid(row=4, column=2, columnspan=2, sticky="ew")

        # Global Settings
        ttk.Label(main, text="Context Switch").grid(row=5, column=0, pady=4)
        self.cs = ttk.Entry(main, width=8)
        self.cs.insert(0, "0")
        self.cs.grid(row=5, column=1)

        ttk.Label(main, text="Time Quantum (RR)").grid(row=6, column=0)
        self.q = ttk.Entry(main, width=8)
        self.q.insert(0, "2")
        self.q.grid(row=6, column=1)

        self.alg_vars = {}
        algos = [
            ("FCFS", fcfs_scheduler),
            ("SJF", sjf_nonpreemptive),
            ("SRTF", srtf_preemptive),
            ("Priority (NP)", priority_nonpreemptive),
            ("Priority (P)", priority_preemptive),
            ("Round Robin", round_robin)
        ]
        ttk.Label(main, text="Algorithms:", font=("Segoe UI", 10, "bold")).grid(row=7, column=0, sticky="w", pady=(10,0))
        for i, (name, _) in enumerate(algos, start=8):
            v = tk.BooleanVar(value=True)
            ttk.Checkbutton(main, text=name, variable=v).grid(row=i, column=0, columnspan=3, sticky="w")
            self.alg_vars[name] = v

        ttk.Button(main, text="Run", command=self.run_all).grid(row=i+1, column=0, pady=10, sticky="ew")

        # Notebook for results
        self.nb = ttk.Notebook(main, width=1000, height=600)
        self.nb.grid(row=i+2, column=0, columnspan=6, pady=10)
        self.last_results = {}

        # Comparison chart
        self.fig = plt.Figure(figsize=(8, 3))
        self.ax = self.fig.subplots()
        self.canvas = FigureCanvasTkAgg(self.fig, master=main)
        self.canvas.get_tk_widget().grid(row=i+3, column=0, columnspan=6, pady=10)

    def add_proc(self):
        try:
            a = int(self.arr.get()); b = int(self.bur.get()); p = int(self.pri.get())
        except ValueError:
            messagebox.showerror("Error", "Enter valid integers")
            return
        pid = f"P{self.next_pid}"
        self.next_pid += 1
        self.processes.append({"pid": pid, "arrival": a, "burst": b, "priority": p})
        self.tree.insert("", "end", values=(pid,a,b,p))

    def remove_proc(self):
        sel = self.tree.selection()
        for s in sel:
            pid = self.tree.item(s, "values")[0]
            self.processes = [p for p in self.processes if p["pid"] != pid]
            self.tree.delete(s)

    def clear_all(self):
        self.processes.clear()
        for s in self.tree.get_children():
            self.tree.delete(s)
        self.next_pid = 1

    def run_all(self):
        if not self.processes:
            messagebox.showerror("No processes", "Add processes first.")
            return
        cs = int(self.cs.get()); q = int(self.q.get())
        for tab in self.nb.tabs():
            self.nb.forget(tab)
        self.last_results.clear()

        algos = {
            "FCFS": fcfs_scheduler,
            "SJF": sjf_nonpreemptive,
            "SRTF": srtf_preemptive,
            "Priority (NP)": priority_nonpreemptive,
            "Priority (P)": priority_preemptive,
            "Round Robin": lambda ps, cs: round_robin(ps, q, cs)
        }

        for name, fn in algos.items():
            if not self.alg_vars[name].get(): continue
            sch, stats = fn(self.processes, cs)
            self.add_result_tab(name, sch, stats)
            self.last_results[name] = stats
        self.plot_comparison()

    def add_result_tab(self, name, sch, stats):
        f = ttk.Frame(self.nb)
        self.nb.add(f, text=name)
        tree = ttk.Treeview(f, columns=("PID","WT","TAT","CT"), show="headings", height=5)
        for c in ("PID","WT","TAT","CT"):
            tree.heading(c, text=c)
        for p in sorted(stats.keys()):
            s = stats[p]
            tree.insert("", "end", values=(p, s["WT"], s["TAT"], s["CT"]))
        tree.grid(row=0,column=0,sticky="w")

        fig = plt.Figure(figsize=(8,2))
        ax = fig.subplots()
        self.draw_gantt(ax, sch)
        can = FigureCanvasTkAgg(fig, master=f)
        can.get_tk_widget().grid(row=1,column=0,padx=5,pady=5)

    def draw_gantt(self, ax, sch):
        ax.clear()
        colors = {}
        ypos = {}
        y = 0
        for pid, s, e in sch:
            if pid == "CS": continue
            ypos[pid] = y
            y += 10
        for pid, s, e in sch:
            if pid == "CS":
                ax.broken_barh([(s, e-s)], (-5, y+10), facecolors='0.8')
                continue
            ax.broken_barh([(s, e-s)], (ypos[pid], 8))
            ax.text((s+e)/2, ypos[pid]+4, pid, ha='center', va='center', fontsize=8)
        ax.set_xlabel("Time")
        ax.set_yticks([v+4 for v in ypos.values()])
        ax.set_yticklabels(list(ypos.keys()))
        ax.grid(True, axis="x", linestyle="--", alpha=0.4)

    def plot_comparison(self):
        self.ax.clear()
        names = list(self.last_results.keys())
        if not names:
            self.ax.text(0.5,0.5,"No algorithms run",ha="center")
            self.canvas.draw()
            return
        wt = [sum(v["WT"] for v in s.values())/len(s) for s in self.last_results.values()]
        tat = [sum(v["TAT"] for v in s.values())/len(s) for s in self.last_results.values()]
        x = range(len(names))
        w = 0.35
        self.ax.bar([i-w/2 for i in x], wt, w, label="Mean WT")
        self.ax.bar([i+w/2 for i in x], tat, w, label="Mean TAT")
        self.ax.legend()
        self.ax.set_xticks(list(x))
        self.ax.set_xticklabels(names, rotation=25)
        self.ax.set_title("Algorithm Comparison")
        self.fig.tight_layout()
        self.canvas.draw()

# ============= MAIN ===================

if __name__ == "__main__":
    root = tk.Tk()
    root.geometry("1200x800")
    app = SchedulerApp(root)
    root.mainloop()
