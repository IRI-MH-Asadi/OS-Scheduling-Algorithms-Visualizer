import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
import matplotlib.pyplot as plt
from collections import deque
import math

# ---------------- Scheduling algorithm implementations ----------------


def insert_context_switch(schedule, cs_time):
    """
    Insert CS segments between different PIDs and shift subsequent segments so CS applies
    to all switches (not only the first). Preserves idle gaps (no shift if next start > current_time).
    """
    if cs_time <= 0 or not schedule:
        return schedule[:]  # no change

    out = []
    current_time = None
    last_pid = None

    for pid, s, e in schedule:
        duration = e - s
        if current_time is None:
            # first segment: keep original start/end
            out.append((pid, s, e))
            current_time = e
            last_pid = pid
            continue

        # Case: there is idle time before this segment starts -> keep original times
        if s >= current_time:
            # If previous PID differs and segment starts exactly at current_time, apply CS before it starts
            if pid != last_pid and s == current_time and cs_time > 0:
                cs_start = current_time
                cs_end = cs_start + cs_time
                out.append(("CS", cs_start, cs_end))
                start = cs_end
                out.append((pid, start, start + duration))
                current_time = start + duration
                last_pid = pid
            else:
                # no overlap, keep original times (idle preserved)
                out.append((pid, s, e))
                current_time = e
                last_pid = pid
        else:
            # s < current_time -> CPU was busy up to current_time; we must start this segment at current_time
            if pid == last_pid:
                # same pid continuing -> extend previous segment
                if out and out[-1][0] == pid:
                    out[-1] = (pid, out[-1][1], current_time + duration)
                else:
                    out.append((pid, current_time, current_time + duration))
                current_time = current_time + duration
            else:
                # different pid and CPU busy -> need CS, then start segment
                cs_start = current_time
                cs_end = cs_start + cs_time
                out.append(("CS", cs_start, cs_end))
                start = cs_end
                out.append((pid, start, start + duration))
                current_time = start + duration
                last_pid = pid

    # Merge adjacent identical pid segments or adjacent CS segments when contiguous
    merged = []
    for seg in out:
        if merged and seg[0] == merged[-1][0] and math.isclose(seg[1], merged[-1][2]):
            merged[-1] = (merged[-1][0], merged[-1][1], seg[2])
        else:
            merged.append(seg)

    return merged


def finalize_schedule(schedule, processes):
    """Compute completion time, WT, TAT for each process based on final schedule."""
    completion = {}
    for pid, s, e in schedule:
        if pid == "CS":
            continue
        completion[pid] = e
    stats = {}
    for p in processes:
        pid = p["pid"]
        if pid in completion:
            comp = completion[pid]
            tat = comp - p["arrival"]
            wt = tat - p["burst"]
            stats[pid] = {"WT": wt, "TAT": tat, "Completion": comp}
        else:
            stats[pid] = {"WT": None, "TAT": None, "Completion": None}
    return stats


def fcfs_scheduler(processes, cs_time=0):
    procs = sorted(processes, key=lambda p: (p["arrival"], p["pid"]))
    t = 0
    sched = []
    for p in procs:
        if t < p["arrival"]:
            t = p["arrival"]
        sched.append((p["pid"], t, t + p["burst"]))
        t += p["burst"]
    sched_cs = insert_context_switch(sched, cs_time)
    stats = finalize_schedule(sched_cs, processes)
    return sched_cs, stats


def sjf_nonpreemptive(processes, cs_time=0):
    procs = [p.copy() for p in processes]
    n = len(procs)
    t = 0
    sched = []
    finished = set()
    while len(finished) < n:
        ready = [p for p in procs if p["arrival"] <= t and p["pid"] not in finished]
        if not ready:
            t = min(p["arrival"] for p in procs if p["pid"] not in finished)
            continue
        chosen = min(ready, key=lambda x: (x["burst"], x["arrival"], x["pid"]))
        sched.append((chosen["pid"], t, t + chosen["burst"]))
        t += chosen["burst"]
        finished.add(chosen["pid"])
    sched_cs = insert_context_switch(sched, cs_time)
    stats = finalize_schedule(sched_cs, processes)
    return sched_cs, stats


def srtf_preemptive(processes, cs_time=0):
    procs = {
        p["pid"]: {"arrival": p["arrival"], "remaining": p["burst"]} for p in processes
    }
    total = sum(p["burst"] for p in processes)
    t = 0
    executed = 0
    sched = []
    while executed < total:
        arrived = [
            pid
            for pid, info in procs.items()
            if info["arrival"] <= t and info["remaining"] > 0
        ]
        if not arrived:
            t += 1
            continue
        pid = min(
            arrived,
            key=lambda x: (
                procs[x]["remaining"],
                next(p["arrival"] for p in processes if p["pid"] == x),
            ),
        )
        start = t
        t += 1
        procs[pid]["remaining"] -= 1
        executed += 1
        if sched and sched[-1][0] == pid and math.isclose(sched[-1][2], start):
            sched[-1] = (pid, sched[-1][1], t)
        else:
            sched.append((pid, start, t))
    sched_cs = insert_context_switch(sched, cs_time)
    stats = finalize_schedule(sched_cs, processes)
    return sched_cs, stats


def priority_nonpreemptive(processes, cs_time=0):
    procs = [p.copy() for p in processes]
    t = 0
    sched = []
    finished = set()
    while len(finished) < len(procs):
        ready = [p for p in procs if p["arrival"] <= t and p["pid"] not in finished]
        if not ready:
            t = min(p["arrival"] for p in procs if p["pid"] not in finished)
            continue
        chosen = min(ready, key=lambda x: (x["priority"], x["arrival"], x["pid"]))
        sched.append((chosen["pid"], t, t + chosen["burst"]))
        t += chosen["burst"]
        finished.add(chosen["pid"])
    sched_cs = insert_context_switch(sched, cs_time)
    stats = finalize_schedule(sched_cs, processes)
    return sched_cs, stats


def priority_preemptive(processes, cs_time=0):
    procs = {
        p["pid"]: {
            "arrival": p["arrival"],
            "remaining": p["burst"],
            "priority": p["priority"],
        }
        for p in processes
    }
    total = sum(p["burst"] for p in processes)
    t = 0
    executed = 0
    sched = []
    while executed < total:
        arrived = [
            pid
            for pid, info in procs.items()
            if info["arrival"] <= t and info["remaining"] > 0
        ]
        if not arrived:
            t += 1
            continue
        pid = min(
            arrived,
            key=lambda x: (
                procs[x]["priority"],
                next(p["arrival"] for p in processes if p["pid"] == x),
            ),
        )
        start = t
        t += 1
        procs[pid]["remaining"] -= 1
        executed += 1
        if sched and sched[-1][0] == pid and math.isclose(sched[-1][2], start):
            sched[-1] = (pid, sched[-1][1], t)
        else:
            sched.append((pid, start, t))
    sched_cs = insert_context_switch(sched, cs_time)
    stats = finalize_schedule(sched_cs, processes)
    return sched_cs, stats


def round_robin(processes, quantum=2, cs_time=0):
    proc_info = {
        p["pid"]: {"arrival": p["arrival"], "remaining": p["burst"]} for p in processes
    }
    arrivals = {}
    for p in processes:
        arrivals.setdefault(p["arrival"], []).append(p["pid"])
    total = sum(p["burst"] for p in processes)
    t = 0
    remaining_total = total
    q = deque()
    sched = []
    while remaining_total > 0:
        if t in arrivals:
            for pid in arrivals[t]:
                q.append(pid)
        if not q:
            # jump to next arrival if any
            future = [time for time in arrivals.keys() if time > t]
            if future:
                t = min(future)
                for pid in arrivals[t]:
                    q.append(pid)
                continue
            else:
                break
        pid = q.popleft()
        info = proc_info[pid]
        slice_time = min(quantum, info["remaining"])
        start = t
        end = t + slice_time
        sched.append((pid, start, end))
        info["remaining"] -= slice_time
        remaining_total -= slice_time
        # enqueue arrivals during slice
        for tt in range(start + 1, end + 1):
            if tt in arrivals:
                for npid in arrivals[tt]:
                    q.append(npid)
        t = end
        if info["remaining"] > 0:
            q.append(pid)
    sched_cs = insert_context_switch(sched, cs_time)
    stats = finalize_schedule(sched_cs, processes)
    return sched_cs, stats


# ---------------- Scrollable Frame Helper ----------------


class ScrollableFrame(ttk.Frame):
    def __init__(self, container, *args, **kwargs):
        super().__init__(container, *args, **kwargs)
        self.canvas = tk.Canvas(self)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.hbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.inner = ttk.Frame(self.canvas)

        self.inner.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(
            yscrollcommand=self.vbar.set, xscrollcommand=self.hbar.set
        )

        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vbar.grid(row=0, column=1, sticky="ns")
        self.hbar.grid(row=1, column=0, sticky="ew")

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        # mousewheel binding for convenience
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel_windows)  # Windows
        self.canvas.bind_all("<Button-4>", self._on_mousewheel_linux)  # Linux up
        self.canvas.bind_all("<Button-5>", self._on_mousewheel_linux)  # Linux down

    def _on_mousewheel_windows(self, event):
        # vertical scroll
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_mousewheel_linux(self, event):
        if event.num == 4:
            self.canvas.yview_scroll(-1, "units")
        elif event.num == 5:
            self.canvas.yview_scroll(1, "units")


# ---------------- Main Application ----------------


class SchedulerApp:
    def __init__(self, root):
        self.root = root
        root.title("OS Scheduling Visualizer — Zoomable + Comparison + Means")
        self.processes = []
        self.next_pid = 1
        sf = ScrollableFrame(root)
        sf.pack(fill="both", expand=True)
        main = sf.inner

        # Input controls
        lbl = ttk.Label(main, text="Add Process", font=("Segoe UI", 12, "bold"))
        lbl.grid(row=0, column=0, columnspan=6, pady=6, sticky="w")
        ttk.Label(main, text="Arrival").grid(row=1, column=0)
        ttk.Label(main, text="Burst").grid(row=1, column=1)
        ttk.Label(main, text="Priority").grid(row=1, column=2)
        self.entry_arr = ttk.Entry(main, width=8)
        self.entry_arr.insert(0, "0")
        self.entry_burst = ttk.Entry(main, width=8)
        self.entry_burst.insert(0, "5")
        self.entry_prio = ttk.Entry(main, width=8)
        self.entry_prio.insert(0, "0")
        self.entry_arr.grid(row=2, column=0)
        self.entry_burst.grid(row=2, column=1)
        self.entry_prio.grid(row=2, column=2)
        ttk.Button(main, text="Add", command=self.add_process).grid(
            row=2, column=3, padx=6
        )

        # Process list
        self.tree = ttk.Treeview(
            main,
            columns=("PID", "Arrival", "Burst", "Priority"),
            show="headings",
            height=6,
        )
        for c in ("PID", "Arrival", "Burst", "Priority"):
            self.tree.heading(c, text=c)
        self.tree.grid(row=3, column=0, columnspan=6, pady=8, sticky="nsew")
        ttk.Button(main, text="Remove Selected", command=self.remove_selected).grid(
            row=4, column=0, columnspan=2, sticky="ew"
        )
        ttk.Button(main, text="Clear All", command=self.clear_all).grid(
            row=4, column=2, columnspan=2, sticky="ew"
        )

        # Settings & algorithm selection
        ttk.Label(main, text="Context Switch").grid(row=5, column=0, pady=(10, 0))
        self.entry_cs = ttk.Entry(main, width=8)
        self.entry_cs.insert(0, "0")
        self.entry_cs.grid(row=5, column=1)
        ttk.Label(main, text="Time Quantum (RR)").grid(row=6, column=0)
        self.entry_q = ttk.Entry(main, width=8)
        self.entry_q.insert(0, "2")
        self.entry_q.grid(row=6, column=1)

        self.alg_vars = {}
        algorithms = [
            ("FCFS", fcfs_scheduler),
            ("SJF (NP)", sjf_nonpreemptive),
            ("SRTF", srtf_preemptive),
            ("Priority (NP)", priority_nonpreemptive),
            ("Priority (P)", priority_preemptive),
            ("Round Robin", round_robin),
        ]
        ttk.Label(main, text="Algorithms:", font=("Segoe UI", 10, "bold")).grid(
            row=7, column=0, sticky="w", pady=(8, 0)
        )
        for idx, (label, func) in enumerate(algorithms, start=8):
            var = tk.BooleanVar(
                value=(label in ("FCFS", "SJF (NP)", "SRTF", "Round Robin"))
            )
            ttk.Checkbutton(main, text=label, variable=var).grid(
                row=idx, column=0, columnspan=3, sticky="w"
            )
            self.alg_vars[label] = (var, func)

        ttk.Button(
            main, text="Run Selected Algorithms", command=self.run_selected
        ).grid(row=14, column=0, columnspan=3, pady=12, sticky="ew")

        # Notebook for algorithm tabs + comparison tab
        self.nb = ttk.Notebook(main, width=1000, height=600)
        self.nb.grid(row=15, column=0, columnspan=6, pady=12, sticky="nsew")
        main.rowconfigure(15, weight=1)
        main.columnconfigure(5, weight=1)

        self.last_results = {}  # name -> {'schedule', 'stats', 'mean_wt', 'mean_tat'}

    # ----- Process list operations -----
    def add_process(self):
        try:
            arrival = int(self.entry_arr.get())
            burst = int(self.entry_burst.get())
            prio = int(self.entry_prio.get())
        except ValueError:
            messagebox.showerror(
                "Input error", "Arrival, Burst and Priority must be integers."
            )
            return
        pid = f"P{self.next_pid}"
        self.next_pid += 1
        p = {"pid": pid, "arrival": arrival, "burst": burst, "priority": prio}
        self.processes.append(p)
        self.tree.insert("", "end", values=(pid, arrival, burst, prio))

    def remove_selected(self):
        sel = self.tree.selection()
        for iid in sel:
            pid = self.tree.item(iid, "values")[0]
            self.processes = [p for p in self.processes if p["pid"] != pid]
            self.tree.delete(iid)

    def clear_all(self):
        self.processes = []
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self.next_pid = 1

    # ----- Run algorithms and display tabs -----
    def run_selected(self):
        if not self.processes:
            messagebox.showerror(
                "No processes", "Add at least one process before running."
            )
            return
        try:
            cs_time = int(self.entry_cs.get())
            q = int(self.entry_q.get())
        except ValueError:
            messagebox.showerror(
                "Input error", "Context switch and quantum must be integers."
            )
            return

        # clear previous tabs
        for tab in self.nb.tabs():
            self.nb.forget(tab)
        self.last_results.clear()

        # run selected algorithms
        for label, (var_func, func) in self.alg_vars.items():
            var, fn = var_func, func
        # alg_vars structure is label -> (tkvar, func), adjust:
        for label, (tkvar, func) in self.alg_vars.items():
            if not tkvar.get():
                continue
            if label.startswith("Round Robin"):
                sched, stats = (
                    func(self.processes, quantum=q, cs_time=cs_time)
                    if func == round_robin
                    else func(self.processes, q, cs_time)
                )
            elif func == round_robin:
                sched, stats = func(self.processes, quantum=q, cs_time=cs_time)
            else:
                # all other functions signature: (processes, cs_time)
                if func in (round_robin,):
                    sched, stats = func(self.processes, quantum=q, cs_time=cs_time)
                else:
                    # priority_preemptive has same signature (processes, cs_time)
                    try:
                        sched, stats = func(self.processes, cs_time)
                    except TypeError:
                        # fallback if signature differs
                        sched, stats = func(self.processes, cs_time)
            # compute means
            wts = [v["WT"] for v in stats.values() if v["WT"] is not None]
            tats = [v["TAT"] for v in stats.values() if v["TAT"] is not None]
            mean_wt = sum(wts) / len(wts) if wts else 0.0
            mean_tat = sum(tats) / len(tats) if tats else 0.0
            self.last_results[label] = {
                "schedule": sched,
                "stats": stats,
                "mean_wt": mean_wt,
                "mean_tat": mean_tat,
            }
            self._add_algorithm_tab(label, sched, stats, mean_wt, mean_tat)

        # add comparison tab (if at least one algorithm run)
        if self.last_results:
            self._add_comparison_tab()

    def _add_algorithm_tab(self, name, schedule, stats, mean_wt, mean_tat):
        frame = ttk.Frame(self.nb)
        self.nb.add(frame, text=name)

        # Treeview with process rows + mean row at bottom
        cols = ("PID", "Arrival", "Burst", "WT", "TAT", "Completion")
        table = ttk.Treeview(frame, columns=cols, show="headings", height=8)
        for c in cols:
            table.heading(c, text=c)
            table.column(c, width=90, anchor="center")
        table.grid(row=0, column=0, sticky="nw", padx=6, pady=6)

        # populate rows
        for p in sorted(self.processes, key=lambda x: x["pid"]):
            pid = p["pid"]
            st = stats.get(pid, {})
            wt = st.get("WT")
            tat = st.get("TAT")
            comp = st.get("Completion")
            table.insert(
                "", "end", values=(pid, p["arrival"], p["burst"], wt, tat, comp)
            )

        # insert mean row (PID column = 'MEAN')
        table.insert(
            "",
            "end",
            values=("MEAN", "", "", round(mean_wt, 2), round(mean_tat, 2), ""),
        )

        # Gantt chart (zoomable) with toolbar
        fig = plt.Figure(figsize=(10, 3))
        ax = fig.subplots()
        self._draw_gantt(ax, schedule)
        canvas = FigureCanvasTkAgg(fig, master=frame)
        canvas_widget = canvas.get_tk_widget()
        # place the canvas using grid (keeps layout consistent)
        canvas_widget.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=6, pady=6)

        # Create a dedicated frame to host the toolbar.
        # We grid this toolbar_frame into the tab; NavigationToolbar2Tk will pack into toolbar_frame.
        toolbar_frame = ttk.Frame(frame)
        toolbar_frame.grid(row=2, column=1, sticky="ew", padx=6, pady=(0, 6))

        toolbar = NavigationToolbar2Tk(canvas, toolbar_frame)
        toolbar.update()

        # make canvas/table expand properly
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)

    def _draw_gantt(self, ax, schedule):
        ax.clear()
        # build pid y positions
        pids = [seg[0] for seg in schedule if seg[0] != "CS"]
        pids = sorted(list(dict.fromkeys(pids)))  # preserve order uniqueness
        if not pids:
            ax.text(0.5, 0.5, "No schedule", ha="center")
            return
        y_map = {pid: i * 10 for i, pid in enumerate(pids)}
        for pid, s, e in schedule:
            if pid == "CS":
                ax.broken_barh(
                    [(s, e - s)],
                    (-6, max(y_map.values()) + 16),
                    facecolors=("0.85",),
                    edgecolor="k",
                )
                ax.text(s + (e - s) / 2, -2, "CS", ha="center", va="center", fontsize=8)
                continue
            y = y_map[pid]
            ax.broken_barh([(s, e - s)], (y, 8), edgecolor="k")
            ax.text(s + (e - s) / 2, y + 4, pid, ha="center", va="center", fontsize=8)
        ax.set_ylim(-10, max(y_map.values()) + 20)
        ax.set_xlabel("Time")
        ax.set_yticks([y + 4 for y in y_map.values()])
        ax.set_yticklabels(list(y_map.keys()))
        ax.grid(True, axis="x", linestyle="--", alpha=0.4)
        ax.relim()
        ax.autoscale_view()

    def _add_comparison_tab(self):
        frame = ttk.Frame(self.nb)
        self.nb.add(frame, text="Comparison")
        fig = plt.Figure(figsize=(10, 4))
        ax = fig.subplots()
        names = []
        mean_wts = []
        mean_tats = []
        for name, data in self.last_results.items():
            names.append(name)
            mean_wts.append(data["mean_wt"])
            mean_tats.append(data["mean_tat"])
        x = range(len(names))
        width = 0.35
        ax.bar([i - width / 2 for i in x], mean_wts, width=width, label="Mean WT")
        ax.bar([i + width / 2 for i in x], mean_tats, width=width, label="Mean TAT")
        ax.set_xticks(list(x))
        ax.set_xticklabels(names, rotation=25, ha="right")
        ax.set_ylabel("Time")
        ax.set_title("Algorithm Comparison (Mean WT & TAT)")
        ax.legend()
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=frame)
        canvas_widget = canvas.get_tk_widget()
        canvas_widget.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)

        # put toolbar in its own frame and grid it (avoid mixing pack/grid in same container)
        toolbar_frame = ttk.Frame(frame)
        toolbar_frame.grid(row=1, column=0, sticky="ew", padx=6, pady=(0, 6))
        toolbar = NavigationToolbar2Tk(canvas, toolbar_frame)
        toolbar.update()

        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)


# ---------------- Run the app ----------------


def main():
    root = tk.Tk()
    root.geometry("1300x800")
    app = SchedulerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
