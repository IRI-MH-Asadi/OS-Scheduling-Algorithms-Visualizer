import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import math
from collections import deque
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib import cm
from matplotlib.colors import to_hex

# ---------------- Improved insert_context_switch (cumulative shifts) ----------------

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

# ---------------- Scheduling algorithms ----------------

def finalize_schedule(schedule, processes):
    completion = {}
    for pid, s, e in schedule:
        if pid == "CS":
            continue
        completion[pid] = e
    stats = {}
    for p in processes:
        pid = p['pid']
        if pid in completion:
            comp = completion[pid]
            tat = comp - p['arrival']
            wt = tat - p['burst']
            stats[pid] = {'WT': wt, 'TAT': tat, 'Completion': comp}
        else:
            stats[pid] = {'WT': None, 'TAT': None, 'Completion': None}
    return stats


def fcfs_scheduler(processes, cs_time=0):
    procs = sorted(processes, key=lambda p: (p['arrival'], p['pid']))
    t = 0
    sched = []
    for p in procs:
        if t < p['arrival']:
            t = p['arrival']
        sched.append((p['pid'], t, t + p['burst']))
        t += p['burst']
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
        ready = [p for p in procs if p['arrival'] <= t and p['pid'] not in finished]
        if not ready:
            t = min(p['arrival'] for p in procs if p['pid'] not in finished)
            continue
        chosen = min(ready, key=lambda x: (x['burst'], x['arrival'], x['pid']))
        sched.append((chosen['pid'], t, t + chosen['burst']))
        t += chosen['burst']
        finished.add(chosen['pid'])
    sched_cs = insert_context_switch(sched, cs_time)
    stats = finalize_schedule(sched_cs, processes)
    return sched_cs, stats


def srtf_preemptive(processes, cs_time=0):
    procs = {p['pid']: {'arrival': p['arrival'], 'remaining': p['burst']} for p in processes}
    total = sum(p['burst'] for p in processes)
    t = 0
    executed = 0
    sched = []
    while executed < total:
        arrived = [pid for pid, info in procs.items() if info['arrival'] <= t and info['remaining'] > 0]
        if not arrived:
            t += 1
            continue
        pid = min(arrived, key=lambda x: (procs[x]['remaining'], next(p['arrival'] for p in processes if p['pid']==x)))
        start = t
        t += 1
        procs[pid]['remaining'] -= 1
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
        ready = [p for p in procs if p['arrival'] <= t and p['pid'] not in finished]
        if not ready:
            t = min(p['arrival'] for p in procs if p['pid'] not in finished)
            continue
        chosen = min(ready, key=lambda x: (x['priority'], x['arrival'], x['pid']))
        sched.append((chosen['pid'], t, t + chosen['burst']))
        t += chosen['burst']
        finished.add(chosen['pid'])
    sched_cs = insert_context_switch(sched, cs_time)
    stats = finalize_schedule(sched_cs, processes)
    return sched_cs, stats


def priority_preemptive(processes, cs_time=0):
    procs = {p['pid']: {'arrival': p['arrival'], 'remaining': p['burst'], 'priority': p['priority']} for p in processes}
    total = sum(p['burst'] for p in processes)
    t = 0
    executed = 0
    sched = []
    while executed < total:
        arrived = [pid for pid, info in procs.items() if info['arrival'] <= t and info['remaining'] > 0]
        if not arrived:
            t += 1
            continue
        pid = min(arrived, key=lambda x: (procs[x]['priority'], next(p['arrival'] for p in processes if p['pid']==x)))
        start = t
        t += 1
        procs[pid]['remaining'] -= 1
        executed += 1
        if sched and sched[-1][0] == pid and math.isclose(sched[-1][2], start):
            sched[-1] = (pid, sched[-1][1], t)
        else:
            sched.append((pid, start, t))
    sched_cs = insert_context_switch(sched, cs_time)
    stats = finalize_schedule(sched_cs, processes)
    return sched_cs, stats


def round_robin(processes, quantum=2, cs_time=0):
    """
    Robust Round Robin:
    - Deterministic ordering of arrivals (by arrival time then pid).
    - Enqueues new arrivals *before* re-enqueuing the process that just ran its slice.
    - Handles arrivals that occur *during* a time slice.
    - Robust idle time advancement.
    """
    # 1. Prepare data structures
    proc_info = {p['pid']: {'arrival': p['arrival'], 'remaining': p['burst']} for p in processes}
    arrivals = {}
    # Sort processes by (arrival, pid) to get deterministic enqueuing order
    for p in sorted(processes, key=lambda x: (x['arrival'], x['pid'])):
        arrivals.setdefault(p['arrival'], []).append(p['pid'])

    total_work = sum(p['burst'] for p in processes)
    remaining_total = total_work

    t = 0
    q = deque()
    in_queue = set()   # Tracks PIDs currently in the deque to prevent duplicates
    sched = []
    
    pid_to_re_enqueue = None # Stores the PID of the process that just finished its slice

    while remaining_total > 0:
        
        # 2. Enqueue processes arriving exactly at the current time 't'
        if t in arrivals:
            for pid in arrivals[t]:
                if proc_info[pid]['remaining'] > 0 and pid not in in_queue:
                    q.append(pid)
                    in_queue.add(pid)

        # 3. Re-enqueue the process that finished its last slice (if any)
        #    This happens *after* new arrivals at time 't' are enqueued.
        if pid_to_re_enqueue:
            if proc_info[pid_to_re_enqueue]['remaining'] > 0:
                if pid_to_re_enqueue not in in_queue:
                    q.append(pid_to_re_enqueue)
                    in_queue.add(pid_to_re_enqueue)
            pid_to_re_enqueue = None # Clear after processing

        # 4. Handle idle CPU
        if not q:
            # Find the minimum arrival time of any *unfinished* process
            # that arrives *after* the current time 't'.
            future_arrivals = [
                p['arrival'] for p in processes 
                if p['arrival'] > t and proc_info[p['pid']]['remaining'] > 0
            ]
            
            if not future_arrivals:
                # No future arrivals and queue is empty, so we must be done.
                break 
            
            # Jump time 't' to the next process arrival
            t = min(future_arrivals)
            # Loop back to the top to enqueue arrivals at this new 't'
            continue

        # 5. Dequeue and run the next process
        pid = q.popleft()
        if pid in in_queue:
            in_queue.remove(pid) # Mark as removed from queue

        # Defensive check (shouldn't be needed if logic is correct)
        if proc_info[pid]['remaining'] <= 0:
            continue

        # 6. Determine run time for this slice
        slice_time = min(quantum, proc_info[pid]['remaining'])
        start = t
        end = t + slice_time

        # 7. Record the schedule segment
        sched.append((pid, start, end))
        proc_info[pid]['remaining'] -= slice_time
        remaining_total -= slice_time

        # 8. Enqueue arrivals that happen *strictly inside* the running slice
        #    (i.e., from start+1 to end-1).
        #    Arrivals at 'end' will be caught by step 2 in the next loop.
        for tt in range(start + 1, end):
            if tt in arrivals:
                for npid in arrivals[tt]:
                    if proc_info[npid]['remaining'] > 0 and npid not in in_queue:
                        q.append(npid)
                        in_queue.add(npid)

        # 9. Advance time to the end of the slice
        t = end

        # 10. Mark this process for re-enqueuing at the *start* of the next loop
        if proc_info[pid]['remaining'] > 0:
            pid_to_re_enqueue = pid
        # (It will be added in step 3 of the next iteration)

    # 11. Finalize schedule with context switches and stats
    sched_cs = insert_context_switch(sched, cs_time)
    stats = finalize_schedule(sched_cs, processes)
    return sched_cs, stats

# ---------------- UI Helpers & Styling ----------------

class ScrollableFrame(ttk.Frame):
    """A scrollable frame with both horizontal and vertical scrollbars."""
    def __init__(self, container, *args, **kwargs):
        super().__init__(container, *args, **kwargs)
        self.canvas = tk.Canvas(self, bg='#f0f2f5')
        self.vbar = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        self.hbar = ttk.Scrollbar(self, orient='horizontal', command=self.canvas.xview)
        self.inner = ttk.Frame(self.canvas)

        self.inner.bind('<Configure>', lambda e: self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.window = self.canvas.create_window((0,0), window=self.inner, anchor='nw')
        self.canvas.configure(yscrollcommand=self.vbar.set, xscrollcommand=self.hbar.set)

        self.canvas.grid(row=0, column=0, sticky='nsew')
        self.vbar.grid(row=0, column=1, sticky='ns')
        self.hbar.grid(row=1, column=0, sticky='ew')

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        # mousewheel scrolling
        self.canvas.bind_all('<MouseWheel>', self._on_mousewheel_windows)
        self.canvas.bind_all('<Button-4>', self._on_mousewheel_linux)
        self.canvas.bind_all('<Button-5>', self._on_mousewheel_linux)

    def _on_mousewheel_windows(self, event):
        self.canvas.yview_scroll(int(-1*(event.delta/120)), 'units')

    def _on_mousewheel_linux(self, event):
        if event.num == 4:
            self.canvas.yview_scroll(-1, 'units')
        elif event.num == 5:
            self.canvas.yview_scroll(1, 'units')

# ---------------- Main App ----------------

class SchedulerApp:
    def __init__(self, root):
        self.root = root
        root.title('OS Scheduling Visualizer')
        root.configure(bg='#f0f2f5')

        # ttk style adjustments
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TButton', font=('Segoe UI', 10), padding=6)
        style.map('TButton', background=[('active', '#4CAF50')])
        style.configure('Accent.TButton', background='#4CAF50', foreground='white')
        style.configure('Treeview', font=('Segoe UI', 10), rowheight=24)
        style.configure('Treeview.Heading', font=('Segoe UI', 10, 'bold'))
        style.configure('TNotebook', background='#e8eef8')
        style.configure('TNotebook.Tab', padding=[10,8], font=('Segoe UI', 10, 'bold'))

        self.processes = []
        self.next_pid = 1
        sf = ScrollableFrame(root)
        sf.pack(fill='both', expand=True)
        main = sf.inner

        # Header
        header = ttk.Label(main, text='OS Scheduling Visualizer', font=('Segoe UI', 16, 'bold'), background='#f0f2f5')
        header.grid(row=0, column=0, columnspan=6, pady=(10,6), sticky='w')

        # Input controls
        ttk.Label(main, text='Arrival').grid(row=1, column=0, sticky='w')
        ttk.Label(main, text='Burst').grid(row=1, column=1, sticky='w')
        ttk.Label(main, text='Priority').grid(row=1, column=2, sticky='w')
        self.entry_arr = ttk.Entry(main, width=8)
        self.entry_burst = ttk.Entry(main, width=8)
        self.entry_prio = ttk.Entry(main, width=8)
        self.entry_arr.insert(0, '0'); self.entry_burst.insert(0, '5'); self.entry_prio.insert(0, '0')
        self.entry_arr.grid(row=2, column=0, padx=4, pady=4)
        self.entry_burst.grid(row=2, column=1, padx=4, pady=4)
        self.entry_prio.grid(row=2, column=2, padx=4, pady=4)
        add_btn = ttk.Button(main, text='Add Process', style='Accent.TButton', command=self.add_process)
        add_btn.grid(row=2, column=3, padx=6)

        # Process Tree
        self.tree = ttk.Treeview(main, columns=('PID','Arrival','Burst','Priority'), show='headings', height=6)
        for c in ('PID','Arrival','Burst','Priority'):
            self.tree.heading(c, text=c)
            self.tree.column(c, width=100, anchor='center')
        self.tree.grid(row=3, column=0, columnspan=6, pady=8, sticky='nsew')

        rm_btn = ttk.Button(main, text='Remove Selected', command=self.remove_selected)
        clr_btn = ttk.Button(main, text='Clear All', command=self.clear_all)
        rm_btn.grid(row=4, column=0, columnspan=2, sticky='ew')
        clr_btn.grid(row=4, column=2, columnspan=2, sticky='ew')

        # Settings
        ttk.Label(main, text='Context Switch (time)').grid(row=5, column=0, sticky='w', pady=(10,0))
        self.entry_cs = ttk.Entry(main, width=8); self.entry_cs.insert(0, '0')
        self.entry_cs.grid(row=5, column=1, sticky='w')
        ttk.Label(main, text='Time Quantum (RR)').grid(row=6, column=0, sticky='w')
        self.entry_q = ttk.Entry(main, width=8); self.entry_q.insert(0, '2')
        self.entry_q.grid(row=6, column=1, sticky='w')

        # Algorithms
        self.alg_vars = {}
        alg_frame = ttk.LabelFrame(main, text='Algorithms')
        alg_frame.grid(row=7, column=0, columnspan=6, sticky='ew', pady=(10,6))
        algs = [
            ('FCFS', fcfs_scheduler),
            ('SJF (NP)', sjf_nonpreemptive),
            ('SRTF', srtf_preemptive),
            ('Priority (NP)', priority_nonpreemptive),
            ('Priority (P)', priority_preemptive),
            ('Round Robin', round_robin)
        ]
        for i, (name, fn) in enumerate(algs):
            var = tk.BooleanVar(value=(name in ('FCFS','SJF (NP)','SRTF','Round Robin')))
            chk = ttk.Checkbutton(alg_frame, text=name, variable=var)
            chk.grid(row=i//3, column=i%3, padx=8, pady=4, sticky='w')
            self.alg_vars[name] = (var, fn)

        run_btn = ttk.Button(main, text='Run Selected', style='Accent.TButton', command=self.run_selected)
        run_btn.grid(row=8, column=0, columnspan=2, pady=10, sticky='ew')

        # Notebook
        self.nb = ttk.Notebook(main)
        self.nb.grid(row=9, column=0, columnspan=6, sticky='nsew', pady=8)
        main.rowconfigure(9, weight=1)
        main.columnconfigure(5, weight=1)

        # storage
        self.last_results = {}
        self.color_map = {}

    # ---- process list ops ----
    def add_process(self):
        try:
            a = int(self.entry_arr.get()); b = int(self.entry_burst.get()); p = int(self.entry_prio.get())
        except ValueError:
            messagebox.showerror('Input error', 'Arrival, Burst and Priority must be integers.')
            return
        pid = f'P{self.next_pid}'; self.next_pid += 1
        proc = {'pid': pid, 'arrival': a, 'burst': b, 'priority': p}
        self.processes.append(proc)
        self.tree.insert('', 'end', values=(pid, a, b, p))

    def remove_selected(self):
        for iid in self.tree.selection():
            pid = self.tree.item(iid, 'values')[0]
            self.processes = [p for p in self.processes if p['pid'] != pid]
            self.tree.delete(iid)

    def clear_all(self):
        self.processes.clear()
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self.next_pid = 1

    # ---- run and render ----
    def run_selected(self):
        if not self.processes:
            messagebox.showerror('No processes', 'Add at least one process before running.')
            return
        try:
            cs_time = int(self.entry_cs.get())
            q = int(self.entry_q.get())
        except ValueError:
            messagebox.showerror('Input error', 'Context switch and quantum must be integers.')
            return

        # prepare color map per process (consistent across tabs)
        pids = [p['pid'] for p in sorted(self.processes, key=lambda x: x['pid'])]
        cmap = plt.colormaps['tab20'] #cm.get_cmap('tab20')
        self.color_map = {}
        for i, pid in enumerate(pids):
            col = cmap(i % 20)
            self.color_map[pid] = to_hex(col)

        # clear tabs
        for t in self.nb.tabs():
            self.nb.forget(t)
        self.last_results.clear()

        # run algorithms
        for label, (tkvar, func) in self.alg_vars.items():
            if not tkvar.get():
                continue
            if func == round_robin:
                sched, stats = func(self.processes, quantum=q, cs_time=cs_time)
            else:
                sched, stats = func(self.processes, cs_time=cs_time)
            wts = [v['WT'] for v in stats.values() if v['WT'] is not None]
            tats = [v['TAT'] for v in stats.values() if v['TAT'] is not None]
            mean_wt = sum(wts)/len(wts) if wts else 0.0
            mean_tat = sum(tats)/len(tats) if tats else 0.0
            self.last_results[label] = {'schedule': sched, 'stats': stats, 'mean_wt': mean_wt, 'mean_tat': mean_tat}
            self._add_algorithm_tab(label, sched, stats, mean_wt, mean_tat)

        if self.last_results:
            self._add_comparison_tab()

    def _add_algorithm_tab(self, name, schedule, stats, mean_wt, mean_tat):
        frame = ttk.Frame(self.nb)
        self.nb.add(frame, text=name)

        # table
        cols = ('PID','Arrival','Burst','WT','TAT','Completion')
        table = ttk.Treeview(frame, columns=cols, show='headings', height=8)
        for c in cols:
            table.heading(c, text=c)
            table.column(c, width=100, anchor='center')
        table.grid(row=0, column=0, sticky='nsew', padx=8, pady=8)

        for p in sorted(self.processes, key=lambda x: x['pid']):
            pid = p['pid']
            st = stats.get(pid, {})
            table.insert('', 'end', values=(pid, p['arrival'], p['burst'], st.get('WT'), st.get('TAT'), st.get('Completion')))

        # mean row
        table.insert('', 'end', values=('MEAN', '', '', round(mean_wt,2), round(mean_tat,2), ''))

        # chart under table
        fig = plt.Figure(figsize=(10, 3))
        ax = fig.subplots()
        self._draw_gantt(ax, schedule)
        canvas = FigureCanvasTkAgg(fig, master=frame)
        canvas_widget = canvas.get_tk_widget()
        canvas_widget.grid(row=1, column=0, sticky='nsew', padx=8, pady=(0,6))

        # toolbar frame to avoid pack/grid mixing
        toolbar_frame = ttk.Frame(frame)
        toolbar_frame.grid(row=2, column=0, sticky='ew', padx=8, pady=(0,8))
        toolbar = NavigationToolbar2Tk(canvas, toolbar_frame)
        toolbar.update()
        canvas.draw()

        # legend for colors
        legend_frame = ttk.Frame(frame)
        legend_frame.grid(row=0, column=1, sticky='nw', padx=8, pady=8)
        ttk.Label(legend_frame, text='Process Colors:', font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        for pid, color in self.color_map.items():
            lf = ttk.Frame(legend_frame)
            lf.pack(anchor='w', pady=1)
            c = tk.Canvas(lf, width=14, height=14)
            c.create_rectangle(0, 0, 14, 14, fill=color, outline='')
            c.pack(side='left', padx=(0,6))
            ttk.Label(lf, text=pid).pack(side='left')

        frame.rowconfigure(1, weight=1)
        frame.columnconfigure(0, weight=1)

    def _draw_gantt(self, ax, schedule):
        ax.clear()
        # build pid y positions (preserve order of appearance)
        pids = []
        for seg in schedule:
            pid = seg[0]
            if pid == 'CS':
                continue
            if pid not in pids:
                pids.append(pid)
        if not pids:
            ax.text(0.5, 0.5, 'No schedule', ha='center')
            return
        y_map = {pid: i*10 for i, pid in enumerate(pids)}
        for pid, s, e in schedule:
            length = e - s
            if pid == 'CS':
                ax.broken_barh([(s, length)], (-6, max(y_map.values())+16), facecolors=('#cccccc',), edgecolor='k')
                ax.text(s + length/2, -2, 'CS', ha='center', va='center', fontsize=8)
            else:
                col = self.color_map.get(pid, '#1f77b4')
                ax.broken_barh([(s, length)], (y_map[pid], 8), facecolors=(col,), edgecolor='k')
                ax.text(s + length/2, y_map[pid]+4, pid, ha='center', va='center', fontsize=8, color='white')

        ax.set_ylim(-10, max(y_map.values())+20)
        ax.set_xlabel('Time')
        ax.set_yticks([y+4 for y in y_map.values()])
        ax.set_yticklabels(list(y_map.keys()))
        
        # Calculate the maximum time value from the schedule
        max_time = max(e for _, _, e in schedule) if schedule else 10
        
        # Set x-axis limits and ticks - this is the key change
        ax.set_xlim(0, max_time)
        
        # Force ticks at every integer value
        ticks = list(range(0, int(max_time) + 1))
        ax.set_xticks(ticks)
        
        # Format tick labels to be readable even with many ticks
        plt.xticks(rotation=45, fontsize=8)
        
        ax.grid(True, axis='x', linestyle='--', alpha=0.4)
        ax.relim()
        ax.autoscale_view()

    def _add_comparison_tab(self):
        frame = ttk.Frame(self.nb)
        self.nb.add(frame, text='Comparison')
        fig = plt.Figure(figsize=(10,4))
        ax = fig.subplots()
        names = []
        mean_wts = []
        mean_tats = []
        for name, data in self.last_results.items():
            names.append(name)
            mean_wts.append(data['mean_wt'])
            mean_tats.append(data['mean_tat'])
        if not names:
            ttk.Label(frame, text='No results to compare').grid()
            return
        x = range(len(names))
        width = 0.35
        ax.bar([i - width/2 for i in x], mean_wts, width=width, label='Mean WT')
        ax.bar([i + width/2 for i in x], mean_tats, width=width, label='Mean TAT')
        ax.set_xticks(list(x))
        ax.set_xticklabels(names, rotation=25, ha='right')
        ax.set_ylabel('Time')
        ax.set_title('Algorithm Comparison (Mean WT & TAT)')
        ax.legend()
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=frame)
        canvas.get_tk_widget().grid(row=0, column=0, sticky='nsew', padx=8, pady=8)
        toolbar_frame = ttk.Frame(frame)
        toolbar_frame.grid(row=1, column=0, sticky='ew', padx=8, pady=(0,8))
        toolbar = NavigationToolbar2Tk(canvas, toolbar_frame)
        toolbar.update()
        canvas.draw()
        frame.rowconfigure(0, weight=1); frame.columnconfigure(0, weight=1)

# ---------------- Run ----------------

def main():
    root = tk.Tk()

    # Try to maximize (Windows) and then request fullscreen (cross-platform).
    # We set an attribute on root so toggles know current state.
    try:
        root.state('zoomed')            # Windows maximize (non-fullscreen)
    except Exception:
        pass
    try:
        root.attributes('-fullscreen', True)  # cross-platform fullscreen request
        root.fullscreen = True
    except Exception:
        root.fullscreen = False

    # Toggle fullscreen with F11, exit fullscreen with Esc
    def toggle_fullscreen(event=None):
        is_fs = getattr(root, 'fullscreen', False)
        root.attributes('-fullscreen', not is_fs)
        root.fullscreen = not is_fs

    def exit_fullscreen(event=None):
        root.attributes('-fullscreen', False)
        root.fullscreen = False
        try:
            root.state('normal')
        except Exception:
            pass

    root.bind('<F11>', toggle_fullscreen)
    root.bind('<Escape>', exit_fullscreen)

    app = SchedulerApp(root)
    root.mainloop()



if __name__ == '__main__':
    main()
### ASADI & GPT, Gemini