import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import math
import csv

# ---------------------------
# Scheduling algorithm utilities
# ---------------------------

def insert_context_switch(schedule, cs_time):
    """Given a schedule list of (pid, start, end), insert 'CS' segments wherever pid changes."""
    if cs_time <= 0:
        return schedule
    if not schedule:
        return schedule
    new = []
    prev_pid = schedule[0][0]
    new.append(schedule[0])
    for pid, s, e in schedule[1:]:
        if pid != prev_pid:
            # insert CS segment between previous end and current start
            prev_end = new[-1][2]
            cs_start = prev_end
            cs_end = cs_start + cs_time
            # shift current segment forward by cs_time
            shifted = (pid, s + cs_time, e + cs_time)
            new[-1] = (new[-1][0], new[-1][1], prev_end)  # unchanged but for clarity
            new.append(("CS", cs_start, cs_end))
            new.append(shifted)
            prev_pid = pid
        else:
            # same pid (adjacent segments of same pid) - merge to avoid unnecessary CS
            last_pid, last_s, last_e = new[-1]
            if pid == last_pid:
                new[-1] = (last_pid, last_s, e)  # extend
            else:
                new.append((pid, s, e))
                prev_pid = pid
    # merge consecutive CS if any
    merged = []
    for seg in new:
        if merged and seg[0] == merged[-1][0] and seg[0] == "CS":
            merged[-1] = (merged[-1][0], merged[-1][1], seg[2])
        else:
            merged.append(seg)
    return merged

def finalize_schedule(schedule, processes):
    """From schedule segments, compute completion time per pid, then compute TAT and WT."""
    completion = {}
    for pid, s, e in schedule:
        if pid == "CS":
            continue
        completion[pid] = e  # last occurrence will be last end
    stats = {}
    for p in processes:
        pid = p['pid']
        if pid in completion:
            comp = completion[pid]
            tat = comp - p['arrival']
            wt = tat - p['burst']
            stats[pid] = {'WT': wt, 'TAT': tat, 'Completion': comp}
        else:
            # process never run (shouldn't happen)
            stats[pid] = {'WT': None, 'TAT': None, 'Completion': None}
    return stats

# ---------------------------
# Actual scheduling algorithm implementations
# Each returns (schedule_list, stats)
# schedule_list = list of (pid, start, end)
# stats = dict pid -> {'WT', 'TAT', 'Completion'}
# ---------------------------

def fcfs_scheduler(processes, cs_time=0):
    procs = sorted(processes, key=lambda p: (p['arrival'], p['pid']))
    time = 0
    schedule = []
    for p in procs:
        if time < p['arrival']:
            time = p['arrival']
        start = time
        end = time + p['burst']
        schedule.append((p['pid'], start, end))
        time = end
    schedule = insert_context_switch(schedule, cs_time)
    stats = finalize_schedule(schedule, processes)
    return schedule, stats

def sjf_nonpreemptive(processes, cs_time=0):
    procs = [p.copy() for p in processes]
    n = len(procs)
    time = 0
    schedule = []
    finished = set()
    while len(finished) < n:
        arrived = [p for p in procs if p['arrival'] <= time and p['pid'] not in finished]
        if not arrived:
            # jump to next arrival
            next_arrival = min([p['arrival'] for p in procs if p['pid'] not in finished])
            time = next_arrival
            continue
        chosen = min(arrived, key=lambda x: (x['burst'], x['arrival'], x['pid']))
        start = time
        end = time + chosen['burst']
        schedule.append((chosen['pid'], start, end))
        time = end
        finished.add(chosen['pid'])
    schedule = insert_context_switch(schedule, cs_time)
    stats = finalize_schedule(schedule, processes)
    return schedule, stats

def srtf_preemptive(processes, cs_time=0):
    procs = {p['pid']: {'arrival': p['arrival'], 'remaining': p['burst'], 'burst': p['burst']} for p in processes}
    time = 0
    schedule = []
    last_pid = None
    # total work
    total = sum(p['burst'] for p in processes)
    executed = 0
    # We'll proceed time unit by unit (assume integer bursts)
    while executed < total:
        # pick process with smallest remaining among arrived
        arrived = [(pid, info) for pid, info in procs.items() if info['arrival'] <= time and info['remaining'] > 0]
        if not arrived:
            time += 1
            continue
        pid, info = min(arrived, key=lambda x: (x[1]['remaining'], processes_pid_to_arrival(processes, x[0]), x[0]))
        # execute this pid for 1 unit (time quantum 1)
        start = time
        time += 1
        end = time
        info['remaining'] -= 1
        executed += 1
        if schedule and schedule[-1][0] == pid and math.isclose(schedule[-1][2], start):
            # extend existing segment
            schedule[-1] = (pid, schedule[-1][1], end)
        else:
            schedule.append((pid, start, end))
        last_pid = pid
    schedule = insert_context_switch(schedule, cs_time)
    stats = finalize_schedule(schedule, processes)
    return schedule, stats

def processes_pid_to_arrival(processes, pid):
    for p in processes:
        if p['pid'] == pid:
            return p['arrival']
    return 0

def priority_nonpreemptive(processes, cs_time=0):
    procs = [p.copy() for p in processes]
    time = 0
    schedule = []
    finished = set()
    while len(finished) < len(procs):
        arrived = [p for p in procs if p['arrival'] <= time and p['pid'] not in finished]
        if not arrived:
            time = min([p['arrival'] for p in procs if p['pid'] not in finished])
            continue
        chosen = min(arrived, key=lambda x: (x['priority'], x['arrival'], x['pid']))
        start = time
        end = time + chosen['burst']
        schedule.append((chosen['pid'], start, end))
        time = end
        finished.add(chosen['pid'])
    schedule = insert_context_switch(schedule, cs_time)
    stats = finalize_schedule(schedule, processes)
    return schedule, stats

def priority_preemptive(processes, cs_time=0):
    procs = {p['pid']: {'arrival': p['arrival'], 'remaining': p['burst'], 'priority': p['priority'], 'burst': p['burst']} for p in processes}
    time = 0
    schedule = []
    total = sum(p['burst'] for p in processes)
    executed = 0
    while executed < total:
        arrived = [(pid, info) for pid, info in procs.items() if info['arrival'] <= time and info['remaining'] > 0]
        if not arrived:
            time += 1
            continue
        pid, info = min(arrived, key=lambda x: (x[1]['priority'], processes_pid_to_arrival(processes, x[0]), x[0]))
        start = time
        time += 1
        end = time
        info['remaining'] -= 1
        executed += 1
        if schedule and schedule[-1][0] == pid and math.isclose(schedule[-1][2], start):
            schedule[-1] = (pid, schedule[-1][1], end)
        else:
            schedule.append((pid, start, end))
    schedule = insert_context_switch(schedule, cs_time)
    stats = finalize_schedule(schedule, processes)
    return schedule, stats

def round_robin(processes, quantum=2, cs_time=0):
    # queue-based RR with arrival times
    proc_info = {p['pid']: {'arrival': p['arrival'], 'remaining': p['burst'], 'burst': p['burst']} for p in processes}
    time = 0
    schedule = []
    from collections import deque
    q = deque()
    # seed queue with earliest arrivals when time reaches them
    remaining_total = sum(p['burst'] for p in processes)
    # create arrival dict
    arrivals = {}
    for p in processes:
        arrivals.setdefault(p['arrival'], []).append(p['pid'])
    max_time_jump = 0
    while remaining_total > 0:
        # enqueue newly arrived
        if time in arrivals:
            for pid in arrivals[time]:
                q.append(pid)
        if not q:
            # jump to next arrival
            future_arrivals = sorted([t for t in arrivals.keys() if t > time])
            if not future_arrivals:
                break
            time = future_arrivals[0]
            for pid in arrivals[time]:
                q.append(pid)
            continue
        pid = q.popleft()
        info = proc_info[pid]
        slice_time = min(quantum, info['remaining'])
        start = time
        end = time + slice_time
        # If other processes arrive during slice, they will be appended at their arrival times
        schedule.append((pid, start, end))
        time = end
        info['remaining'] -= slice_time
        remaining_total -= slice_time
        # enqueue newly arrived during this slice
        for t in range(start+1, end+1):
            if t in arrivals:
                for newpid in arrivals[t]:
                    q.append(newpid)
        if info['remaining'] > 0:
            q.append(pid)
    schedule = insert_context_switch(schedule, cs_time)
    stats = finalize_schedule(schedule, processes)
    return schedule, stats

# ---------------------------
# UI + plotting
# ---------------------------

class SchedulerApp:
    def __init__(self, root):
        self.root = root
        root.title("OS Scheduling Visualizer - Simple for lecture")
        self.processes = []  # list of dicts with pid, arrival, burst, priority
        self.next_pid = 1

        # left frame: process input
        left = ttk.Frame(root, padding=8)
        left.grid(row=0, column=0, sticky="nsew")

        ttk.Label(left, text="Add Process").grid(row=0, column=0, columnspan=4)
        ttk.Label(left, text="Arrival").grid(row=1, column=0)
        ttk.Label(left, text="Burst").grid(row=1, column=1)
        ttk.Label(left, text="Priority").grid(row=1, column=2)

        self.entry_arrival = ttk.Entry(left, width=8)
        self.entry_burst = ttk.Entry(left, width=8)
        self.entry_priority = ttk.Entry(left, width=8)

        self.entry_arrival.insert(0, "0")
        self.entry_burst.insert(0, "5")
        self.entry_priority.insert(0, "0")

        self.entry_arrival.grid(row=2, column=0)
        self.entry_burst.grid(row=2, column=1)
        self.entry_priority.grid(row=2, column=2)

        ttk.Button(left, text="Add", command=self.add_process).grid(row=2, column=3, padx=4)

        self.tree = ttk.Treeview(left, columns=("pid","arrival","burst","priority"), show="headings", height=8)
        for c in ("pid","arrival","burst","priority"):
            self.tree.heading(c, text=c.capitalize())
            self.tree.column(c, width=60, anchor='center')
        self.tree.grid(row=3, column=0, columnspan=4, pady=8)

        ttk.Button(left, text="Remove Selected", command=self.remove_selected).grid(row=4, column=0, columnspan=2, sticky="ew", pady=4)
        ttk.Button(left, text="Clear All", command=self.clear_all).grid(row=4, column=2, columnspan=2, sticky="ew", pady=4)

        # middle frame: options
        mid = ttk.Frame(root, padding=8)
        mid.grid(row=0, column=1, sticky="nsew")

        ttk.Label(mid, text="Global Settings").grid(row=0, column=0, columnspan=2)
        ttk.Label(mid, text="Context Switch (time)").grid(row=1, column=0, sticky="w")
        self.entry_cs = ttk.Entry(mid, width=8)
        self.entry_cs.insert(0, "0")
        self.entry_cs.grid(row=1, column=1, sticky="w")

        ttk.Label(mid, text="Time Quantum (RR)").grid(row=2, column=0, sticky="w")
        self.entry_q = ttk.Entry(mid, width=8)
        self.entry_q.insert(0, "2")
        self.entry_q.grid(row=2, column=1, sticky="w")

        ttk.Label(mid, text="Choose algorithms:").grid(row=3, column=0, columnspan=2, pady=(8,0), sticky="w")
        # algorithm checkbuttons
        self.alg_vars = {}
        algs = [
            ("FCFS", "FCFS"),
            ("SJF (non-preemptive)", "SJF"),
            ("SRTF (preemptive SJF)", "SRTF"),
            ("Priority (non-preemptive)", "PRIO_NP"),
            ("Priority (preemptive)", "PRIO_P"),
            ("Round Robin", "RR")
        ]
        r = 4
        for label, key in algs:
            var = tk.BooleanVar(value=(key in ("FCFS","SJF","SRTF","RR")))
            cb = ttk.Checkbutton(mid, text=label, variable=var)
            cb.grid(row=r, column=0, columnspan=2, sticky="w")
            self.alg_vars[key] = var
            r += 1

        ttk.Button(mid, text="Run Selected", command=self.run_selected).grid(row=r, column=0, columnspan=2, pady=(12,0))
        ttk.Button(mid, text="Export Results CSV", command=self.export_csv).grid(row=r+1, column=0, columnspan=2, pady=(6,0))

        # right frame: results & plots
        right = ttk.Frame(root, padding=8)
        right.grid(row=0, column=2, sticky="nsew")
        ttk.Label(right, text="Results & Gantt Charts").grid(row=0, column=0)

        # Notebook for per-algo results
        self.nb = ttk.Notebook(right, width=800, height=500)
        self.nb.grid(row=1, column=0, sticky="nsew", pady=4)

        # Comparison canvas below notebook
        cmp_frame = ttk.Frame(right)
        cmp_frame.grid(row=2, column=0, sticky="nsew", pady=8)
        ttk.Label(cmp_frame, text="Comparison (mean WT & mean TAT)").grid(row=0, column=0)
        self.cmp_fig = plt.Figure(figsize=(6,2.5))
        self.cmp_ax = self.cmp_fig.subplots()
        self.cmp_canvas = FigureCanvasTkAgg(self.cmp_fig, master=cmp_frame)
        self.cmp_canvas.get_tk_widget().grid(row=1, column=0)

        # storage for last results
        self.last_results = {}  # key: alg name -> {'schedule', 'stats', 'procs'}

    # --- Process list management
    def add_process(self):
        try:
            arrival = int(self.entry_arrival.get())
            burst = int(self.entry_burst.get())
            priority = int(self.entry_priority.get())
        except ValueError:
            messagebox.showerror("Input error", "Arrival, Burst and Priority must be integers.")
            return
        pid = f"P{self.next_pid}"
        self.next_pid += 1
        p = {'pid': pid, 'arrival': arrival, 'burst': burst, 'priority': priority}
        self.processes.append(p)
        self.tree.insert("", "end", values=(pid, arrival, burst, priority))

    def remove_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        for iid in sel:
            vals = self.tree.item(iid, 'values')
            pid = vals[0]
            # remove from processes
            self.processes = [p for p in self.processes if p['pid'] != pid]
            self.tree.delete(iid)

    def clear_all(self):
        self.processes = []
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self.next_pid = 1

    # --- Running & plotting
    def run_selected(self):
        if not self.processes:
            messagebox.showerror("No processes", "Add at least one process before running.")
            return
        try:
            cs_time = int(self.entry_cs.get())
            q = int(self.entry_q.get())
        except ValueError:
            messagebox.showerror("Input error", "Context switch and quantum must be integers.")
            return

        # clear notebook
        for tab in self.nb.tabs():
            self.nb.forget(tab)
        self.last_results.clear()

        algs_to_run = []
        if self.alg_vars['FCFS'].get(): algs_to_run.append(("FCFS", fcfs_scheduler))
        if self.alg_vars['SJF'].get(): algs_to_run.append(("SJF (non-preemptive)", sjf_nonpreemptive))
        if self.alg_vars['SRTF'].get(): algs_to_run.append(("SRTF (preemptive)", srtf_preemptive))
        if self.alg_vars['PRIO_NP'].get(): algs_to_run.append(("Priority (non-preemptive)", priority_nonpreemptive))
        if self.alg_vars['PRIO_P'].get(): algs_to_run.append(("Priority (preemptive)", priority_preemptive))
        if self.alg_vars['RR'].get(): algs_to_run.append(("Round Robin", lambda ps, cs: round_robin(ps, quantum=q, cs_time=cs)))

        for name, fn in algs_to_run:
            schedule, stats = fn(self.processes, cs_time)
            self.last_results[name] = {'schedule': schedule, 'stats': stats}
            self.add_result_tab(name, schedule, stats)

        # plot comparison
        self.plot_comparison()

    def add_result_tab(self, name, schedule, stats):
        frame = ttk.Frame(self.nb)
        self.nb.add(frame, text=name)
        # left: table of per-process WT/TAT
        tbl = ttk.Treeview(frame, columns=('pid', 'arrival','burst','WT','TAT','Completion'), show='headings', height=8)
        for c in ('pid','arrival','burst','WT','TAT','Completion'):
            tbl.heading(c, text=c)
            tbl.column(c, width=80, anchor='center')
        tbl.grid(row=0,column=0, sticky="n")

        # populate table
        for p in sorted(self.processes, key=lambda x: x['pid']):
            pid = p['pid']
            st = stats.get(pid, {})
            wt = st.get('WT')
            tat = st.get('TAT')
            comp = st.get('Completion')
            tbl.insert("", "end", values=(pid, p['arrival'], p['burst'], wt, tat, comp))

        # show means
        wts = [v['WT'] for v in stats.values() if v['WT'] is not None]
        tats = [v['TAT'] for v in stats.values() if v['TAT'] is not None]
        mean_wt = sum(wts)/len(wts) if wts else 0
        mean_tat = sum(tats)/len(tats) if tats else 0
        ttk.Label(frame, text=f"Mean WT: {mean_wt:.2f}    Mean TAT: {mean_tat:.2f}").grid(row=1, column=0, pady=6)

        # right: gantt chart
        fig = plt.Figure(figsize=(8,2))
        ax = fig.subplots()
        self.draw_gantt(ax, schedule)
        canvas = FigureCanvasTkAgg(fig, master=frame)
        canvas.get_tk_widget().grid(row=0, column=1, rowspan=3, padx=8, pady=4)

    def draw_gantt(self, ax, schedule):
        ax.clear()
        # gather y positions per pid
        pids = sorted({seg[0] for seg in schedule if seg[0] != "CS"})
        if not pids:
            ax.text(0.5,0.5,"No schedule", ha='center')
            return
        y_map = {pid: i*10 for i,pid in enumerate(pids)}
        # draw bars
        for seg in schedule:
            pid, s, e = seg
            length = e - s
            if pid == "CS":
                ax.broken_barh([(s, length)], ( -5,  max(10, len(pids)*10 + 5)), facecolors=('0.7',), edgecolor='k')
                # annotate
                ax.text(s + length/2, -1, "CS", ha='center', va='center', fontsize=8)
            else:
                y = y_map[pid]
                ax.broken_barh([(s, length)], (y, 8), edgecolor='k', linewidth=0.8)
                ax.text(s + length/2, y+4, pid, ha='center', va='center', fontsize=8)
        ax.set_ylim(-10, max(y_map.values())+20)
        ax.set_xlabel("Time")
        ax.set_yticks([y+4 for y in y_map.values()])
        ax.set_yticklabels(list(y_map.keys()))
        ax.grid(True, axis='x', linestyle='--', alpha=0.4)

    def plot_comparison(self):
        self.cmp_ax.clear()
        names = []
        mean_wts = []
        mean_tats = []
        for name, res in self.last_results.items():
            stats = res['stats']
            wts = [v['WT'] for v in stats.values() if v['WT'] is not None]
            tats = [v['TAT'] for v in stats.values() if v['TAT'] is not None]
            mean_wt = sum(wts)/len(wts) if wts else 0
            mean_tat = sum(tats)/len(tats) if tats else 0
            names.append(name)
            mean_wts.append(mean_wt)
            mean_tats.append(mean_tat)
        if not names:
            self.cmp_ax.text(0.5,0.5,"No algorithms run yet", ha='center')
            self.cmp_canvas.draw()
            return
        x = range(len(names))
        width = 0.35
        self.cmp_ax.bar([i - width/2 for i in x], mean_wts, width=width, label='Mean WT')
        self.cmp_ax.bar([i + width/2 for i in x], mean_tats, width=width, label='Mean TAT')
        self.cmp_ax.set_xticks(x)
        self.cmp_ax.set_xticklabels(names, rotation=25, ha='right')
        self.cmp_ax.legend()
        self.cmp_ax.set_ylabel("Time")
        self.cmp_ax.set_title("Algorithm Comparison")
        self.cmp_fig.tight_layout()
        self.cmp_canvas.draw()

    def export_csv(self):
        if not self.last_results:
            messagebox.showinfo("Nothing to export", "Run algorithms first, then export.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV","*.csv")])
        if not path:
            return
        # We'll write a CSV with per-algorithm aggregates and per-process stats
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            for name, res in self.last_results.items():
                writer.writerow([name])
                writer.writerow(["PID","Arrival","Burst","WT","TAT","Completion"])
                stats = res['stats']
                for p in sorted(self.processes, key=lambda x:x['pid']):
                    pid = p['pid']
                    st = stats.get(pid, {})
                    writer.writerow([pid, p['arrival'], p['burst'], st.get('WT'), st.get('TAT'), st.get('Completion')])
                writer.writerow([])
        messagebox.showinfo("Exported", f"Results exported to {path}")


# ---------------------------
# Run the GUI
# ---------------------------
def main():
    root = tk.Tk()
    app = SchedulerApp(root)
    root.geometry("1300x700")
    root.mainloop()

if __name__ == "__main__":
    main()
