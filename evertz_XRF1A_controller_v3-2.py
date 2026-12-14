
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import random

# ---------------------------------------------------------
# EVERTZ XRF1A 16x16 RF ROUTER - V3.2 / RF SIMULATION
# ---------------------------------------------------------

NAVY = "#082d60"
BLUE = "#174f89"
GREEN = "#16a05a"
RED = "#e32636"
ORANGE = "#e69a22"

# Grey application background
PALE = "#d9dde3"

GREY = "#65758a"
WHITE = "#ffffff"
DARK = "#172b4d"

TOTAL_PORTS = 16


class RouterController:

    def __init__(self, root):

        self.root = root
        self.root.title("Evertz XRF1A - 16x16 Router Controller v3.2")
        self.root.geometry("1500x950")
        self.root.minsize(1150, 750)
        self.root.configure(bg=PALE)
        self.build_menu()

        self.inputs = [f"INPUT {i+1}" for i in range(TOTAL_PORTS)]
        self.outputs = [f"OUTPUT {i+1}" for i in range(TOTAL_PORTS)]

        # Initial simulation routing
        self.routes = {i: i for i in range(TOTAL_PORTS)}

        self.selected_input = None
        self.selected_output = None

        self.last_action = "Application started"
        self.activity_log = []

        self.input_buttons = []
        self.output_buttons = []

        self.rf_samples = []
        self.rf_alarms = []
        self.rf_low_threshold = -65.0
        self.rf_high_threshold = -20.0
        self.rf_poll_ms = 3000
        self.rf_device_ip = "192.168.50.11"
        self.rf_mode = "SIMULATION"
        self.rf_monitor_running = True
        self.rf_after_id = None
        self.rf_last_alarm_state = {}
        self.rf_settings_path = Path.home() / ".evertz_xrf1a_rf_settings.json"
        self.load_rf_settings()
        self.build_ui()
        self.refresh_all()
        self.update_clock()
        self.update_rf_monitor()

    # -----------------------------------------------------
    # MAIN UI WITH VERTICAL SCROLLING
    # -----------------------------------------------------

    def build_ui(self):

        header = tk.Frame(self.root, bg=NAVY, height=90)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="EVERTZ XRF1A",
            bg=NAVY,
            fg=WHITE,
            font=("Arial", 22, "bold")
        ).pack(side="left", padx=25)

        tk.Label(
            header,
            text="16 × 16 RF ROUTER CONTROLLER",
            bg=NAVY,
            fg=WHITE,
            font=("Arial", 13, "bold")
        ).pack(side="left", padx=15)

        # -------------------------------------------------
        # GMT AND IST CLOCKS - SIDE BY SIDE
        # -------------------------------------------------

        clock_panel = tk.Frame(
            header,
            bg=NAVY
        )
        clock_panel.pack(
            side="right",
            padx=18,
            pady=7
        )

        # GMT CLOCK PANEL
        gmt_box = tk.Frame(
            clock_panel,
            bg="#061F43",
            highlightbackground="#65B8F0",
            highlightthickness=1,
            padx=12,
            pady=4
        )
        gmt_box.pack(
            side="left",
            padx=(0, 8)
        )

        tk.Label(
            gmt_box,
            text="GMT  |  UTC +00:00",
            bg="#061F43",
            fg="#65C7FF",
            font=("Arial", 9, "bold")
        ).pack()

        self.gmt_clock_label = tk.Label(
            gmt_box,
            text="",
            bg="#061F43",
            fg="#FFFFFF",
            font=("Consolas", 15, "bold"),
            justify="center"
        )
        self.gmt_clock_label.pack(pady=(2, 0))

        # IST CLOCK PANEL
        ist_box = tk.Frame(
            clock_panel,
            bg="#123F70",
            highlightbackground="#65B8F0",
            highlightthickness=1,
            padx=12,
            pady=4
        )
        ist_box.pack(
            side="left"
        )

        tk.Label(
            ist_box,
            text="IST  |  UTC +05:30",
            bg="#123F70",
            fg="#FFD36A",
            font=("Arial", 9, "bold")
        ).pack()

        self.ist_clock_label = tk.Label(
            ist_box,
            text="",
            bg="#123F70",
            fg="#FFFFFF",
            font=("Consolas", 15, "bold"),
            justify="center"
        )
        self.ist_clock_label.pack(pady=(2, 0))

        # -------------------------------------------------
        # MAIN WORKSPACE TABS
        # -------------------------------------------------

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True)
        routing_tab = tk.Frame(self.notebook, bg=PALE)
        self.notebook.add(routing_tab, text="Routing & System")
        container = tk.Frame(routing_tab, bg=PALE)
        container.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(
            container,
            bg=PALE,
            highlightthickness=0
        )

        scrollbar = ttk.Scrollbar(
            container,
            orient="vertical",
            command=self.canvas.yview
        )

        self.canvas.configure(
            yscrollcommand=scrollbar.set
        )

        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.content_frame = tk.Frame(
            self.canvas,
            bg=PALE
        )

        self.canvas_window = self.canvas.create_window(
            (0, 0),
            window=self.content_frame,
            anchor="nw"
        )

        self.content_frame.bind(
            "<Configure>",
            self.update_scroll_region
        )

        self.canvas.bind(
            "<Configure>",
            self.resize_content
        )

        # Mouse wheel scrolling
        self.canvas.bind_all(
            "<MouseWheel>",
            self.mouse_scroll
        )

        self.build_routing_panel(self.content_frame)
        self.build_monitor_panel(self.content_frame)
        self.build_rf_monitor_tabs()

        # -------------------------------------------------
        # FOOTER
        # -------------------------------------------------

        footer = tk.Frame(
            self.root,
            bg=NAVY,
            height=32
        )
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)

        tk.Label(
            footer,
            text="V3.0 | RF TELEMETRY SIMULATION — LIVE SNMP NOT CONFIGURED",
            bg=NAVY,
            fg="#ffdc80",
            font=("Arial", 10, "bold")
        ).pack(side="left", padx=15, pady=5)

        self.status_label = tk.Label(
            footer,
            text="Ready",
            bg=NAVY,
            fg=WHITE,
            font=("Arial", 10)
        )
        self.status_label.pack(side="right", padx=15)

    # -----------------------------------------------------
    # TOP MENU BAR
    # -----------------------------------------------------

    def build_menu(self):
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Import Configuration...", command=self.import_json)
        file_menu.add_command(label="Export Configuration (JSON)...", command=self.export_json)
        file_menu.add_command(label="Export Route Table (CSV)...", command=self.export_csv)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        tools_menu = tk.Menu(menubar, tearoff=0)
        tools_menu.add_command(label="Reset All Routes", command=self.reset_routes)
        tools_menu.add_command(label="Clear Activity Log", command=self.clear_activity_log)
        tools_menu.add_command(label="Clear Selection", command=self.cancel_selection)
        tools_menu.add_command(label="Clear RF History", command=self.clear_rf_history)
        menubar.add_cascade(label="Tools", menu=tools_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Quick Help", command=self.show_help)
        help_menu.add_command(label="Keyboard Shortcuts", command=self.show_shortcuts)
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self.show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menubar)

        # Convenient top-level shortcuts.
        self.root.bind("<Control-e>", lambda event: self.export_json())
        self.root.bind("<Control-o>", lambda event: self.import_json())
        self.root.bind("<Control-r>", lambda event: self.reset_routes())
        self.root.bind("<F1>", lambda event: self.show_help())

    def show_help(self):
        messagebox.showinfo(
            "Quick Help - Evertz XRF1A",
            "ROUTING\n"
            "1. Select an INPUT port.\n"
            "2. Select an OUTPUT port.\n"
            "3. Click TAKE / ROUTE and confirm.\n\n"
            "PORT MANAGEMENT\n"
            "Select a port before using Rename Input or Rename Output.\n\n"
            "MONITORING\n"
            "Use the search box to filter the route table. Select a table row\n"
            "to inspect that output. The activity log records changes.\n\n"
            "CONFIGURATION\n"
            "Use File > Import/Export to load or save router configurations.\n\n"
            "RF monitoring includes clearly labelled simulated readings.\n"
            "Live SNMP polling is not enabled until the exact XRF1A model,\n"
            "firmware and Evertz MIB/OIDs are confirmed."
        )

    def show_shortcuts(self):
        messagebox.showinfo(
            "Keyboard Shortcuts",
            "Ctrl + O    Import configuration\n"
            "Ctrl + E    Export configuration (JSON)\n"
            "Ctrl + R    Reset all routes\n"
            "F1              Open Quick Help"
        )

    def show_about(self):
        messagebox.showinfo(
            "About Evertz XRF1A Controller",
            "EVERTZ XRF1A - 16x16 RF ROUTER CONTROLLER\n\n"
            "A desktop simulation interface for managing 16 input and\n"
            "16 output routes, monitoring route status, and exporting\n"
            "configuration data.\n\n"
            "Version: 3.1\n"
            "Operating mode: Simulation; live SNMP pending\n"
            "Configured device IP: 192.168.50.11"
        )

    def reset_routes(self):
        if not messagebox.askyesno(
            "Reset Routes",
            "Restore the default one-to-one routing (OUT 1 to IN 1, etc.)?"
        ):
            return

        self.routes = {i: i for i in range(TOTAL_PORTS)}
        self.selected_input = None
        self.selected_output = None
        self.last_action = "Routes reset to default one-to-one mapping"
        self.add_activity(self.last_action)
        self.status_label.config(text="Default routing restored")
        self.refresh_all()

    def clear_activity_log(self):
        if not self.activity_log:
            messagebox.showinfo("Activity Log", "The activity log is already empty.")
            return
        if not messagebox.askyesno("Clear Activity Log", "Clear all recorded activity?"):
            return
        self.activity_log.clear()
        if hasattr(self, "activity_text"):
            self.activity_text.config(state="normal")
            self.activity_text.delete("1.0", "end")
            self.activity_text.config(state="disabled")
        self.status_label.config(text="Activity log cleared")

    def import_json(self):
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Import Router Configuration",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")]
        )
        if not path:
            return

        try:
            with open(path, "r", encoding="utf-8") as file:
                data = json.load(file)

            input_data = data.get("inputs", {})
            output_data = data.get("outputs", {})
            route_data = data.get("routes", {})
            new_inputs = [str(input_data.get(str(i + 1), f"INPUT {i + 1}"))
                          for i in range(TOTAL_PORTS)]
            new_outputs = [str(output_data.get(str(i + 1), f"OUTPUT {i + 1}"))
                           for i in range(TOTAL_PORTS)]
            new_routes = {}
            for output_number, route in route_data.items():
                output_index = int(output_number) - 1
                input_index = int(route["input_number"]) - 1
                if not (0 <= output_index < TOTAL_PORTS and 0 <= input_index < TOTAL_PORTS):
                    raise ValueError("A route contains a port number outside the 1-16 range.")
                new_routes[output_index] = input_index

            if not messagebox.askyesno(
                "Confirm Import",
                "Replace the current port names and routes with this configuration?"
            ):
                return

            self.inputs = new_inputs
            self.outputs = new_outputs
            self.routes = new_routes
            self.selected_input = None
            self.selected_output = None
            self.last_action = f"Configuration imported: {Path(path).name}"
            self.add_activity(self.last_action)
            self.status_label.config(text="Configuration imported successfully")
            self.refresh_all()
            messagebox.showinfo("Import Successful", "Router configuration loaded.")

        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            messagebox.showerror("Import Error", f"Could not import configuration:\n{exc}")

    def export_csv(self):
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export Route Table",
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")]
        )
        if not path:
            return

        try:
            import csv
            with open(path, "w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["Output Number", "Output Name", "Input Number", "Input Name", "Status"])
                for output_index in range(TOTAL_PORTS):
                    if output_index in self.routes:
                        input_index = self.routes[output_index]
                        writer.writerow([output_index + 1, self.outputs[output_index],
                                         input_index + 1, self.inputs[input_index], "ROUTED"])
                    else:
                        writer.writerow([output_index + 1, self.outputs[output_index], "", "", "NOT ROUTED"])
            self.add_activity(f"Route table exported: {Path(path).name}")
            self.status_label.config(text="Route table exported to CSV")
            messagebox.showinfo("Export Successful", f"Route table exported to:\n{path}")
        except OSError as exc:
            messagebox.showerror("CSV Export Error", str(exc))

    def update_scroll_region(self, event=None):

        self.canvas.configure(
            scrollregion=self.canvas.bbox("all")
        )

    def resize_content(self, event):

        self.canvas.itemconfigure(
            self.canvas_window,
            width=event.width
        )

    def mouse_scroll(self, event):

        self.canvas.yview_scroll(
            int(-1 * (event.delta / 120)),
            "units"
        )

    # -----------------------------------------------------
    # ROUTING PANEL
    # -----------------------------------------------------

    def build_routing_panel(self, parent):

        panel = tk.Frame(parent, bg=PALE)
        panel.pack(fill="x", padx=15, pady=10)

        tk.Label(
            panel,
            text="ROUTING CONTROL",
            bg=PALE,
            fg=NAVY,
            font=("Arial", 16, "bold")
        ).pack(anchor="w", pady=(0, 8))

        self.make_port_section(
            panel,
            "INPUT PORTS",
            True
        )

        self.make_port_section(
            panel,
            "OUTPUT PORTS",
            False
        )

        # Routing selection
        controls = tk.Frame(
            panel,
            bg=WHITE,
            bd=1,
            relief="solid"
        )
        controls.pack(fill="x", pady=8)

        tk.Label(
            controls,
            text="ROUTING SELECTION",
            bg=WHITE,
            fg=NAVY,
            font=("Arial", 12, "bold")
        ).pack(pady=(8, 4))

        self.selection_label = tk.Label(
            controls,
            text="Select an input and an output",
            bg=WHITE,
            fg=DARK,
            font=("Arial", 11, "bold")
        )
        self.selection_label.pack(pady=4)

        button_row = tk.Frame(
            controls,
            bg=WHITE
        )
        button_row.pack(pady=8)

        tk.Button(
            button_row,
            text="TAKE / ROUTE",
            bg=GREEN,
            fg=WHITE,
            activebackground=GREEN,
            font=("Arial", 11, "bold"),
            width=16,
            command=self.take_route
        ).pack(side="left", padx=8)

        tk.Button(
            button_row,
            text="CANCEL",
            bg=GREY,
            fg=WHITE,
            font=("Arial", 10, "bold"),
            width=12,
            command=self.cancel_selection
        ).pack(side="left", padx=8)

        # Port management
        tools = tk.LabelFrame(
            panel,
            text="PORT MANAGEMENT",
            bg=WHITE,
            fg=NAVY,
            font=("Arial", 11, "bold")
        )
        tools.pack(fill="x", pady=8)

        tool_row = tk.Frame(
            tools,
            bg=WHITE
        )
        tool_row.pack(pady=8)

        tk.Button(
            tool_row,
            text="Rename Input",
            command=self.rename_input,
            bg=BLUE,
            fg=WHITE,
            width=15
        ).pack(side="left", padx=5)

        tk.Button(
            tool_row,
            text="Rename Output",
            command=self.rename_output,
            bg=BLUE,
            fg=WHITE,
            width=15
        ).pack(side="left", padx=5)

        tk.Button(
            tool_row,
            text="Export JSON",
            command=self.export_json,
            bg=NAVY,
            fg=WHITE,
            width=15
        ).pack(side="left", padx=5)

    # -----------------------------------------------------
    # INPUT / OUTPUT PORT SECTIONS
    # -----------------------------------------------------

    def make_port_section(self, parent, title, is_input):

        section = tk.LabelFrame(
            parent,
            text=title,
            bg=WHITE,
            fg=NAVY,
            font=("Arial", 12, "bold"),
            padx=8,
            pady=8
        )
        section.pack(fill="x", pady=6)

        grid = tk.Frame(
            section,
            bg=WHITE
        )
        grid.pack(fill="x")

        buttons = []

        for i in range(TOTAL_PORTS):

            row = i // 8
            col = i % 8

            btn = tk.Button(
                grid,
                text="",
                width=14,
                height=3,
                wraplength=110,
                font=("Arial", 8, "bold"),
                relief="raised",
                bd=2,
                command=lambda n=i, inp=is_input:
                    self.select_input(n) if inp
                    else self.select_output(n)
            )

            btn.grid(
                row=row,
                column=col,
                padx=3,
                pady=4,
                sticky="nsew"
            )

            buttons.append(btn)

        for col in range(8):
            grid.columnconfigure(
                col,
                weight=1
            )

        if is_input:
            self.input_buttons = buttons
        else:
            self.output_buttons = buttons

        return section

    # -----------------------------------------------------
    # SYSTEM MONITORING PANEL
    # -----------------------------------------------------

    def build_monitor_panel(self, parent):

        panel = tk.Frame(
            parent,
            bg=PALE
        )
        panel.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=10
        )

        tk.Label(
            panel,
            text="SYSTEM MONITORING",
            bg=PALE,
            fg=NAVY,
            font=("Arial", 16, "bold")
        ).pack(anchor="w", pady=(0, 8))

        # Monitoring counters
        stats = tk.Frame(
            panel,
            bg=PALE
        )
        stats.pack(fill="x", pady=4)

        self.route_count_label = self.make_stat_card(
            stats,
            "ACTIVE ROUTES",
            "0",
            GREEN
        )

        self.unassigned_label = self.make_stat_card(
            stats,
            "UNASSIGNED",
            "0",
            RED
        )

        self.monitor_status_label = self.make_stat_card(
            stats,
            "SYSTEM STATUS",
            "SIMULATION",
            BLUE
        )

        # Selected route
        selected = tk.LabelFrame(
            panel,
            text="SELECTED ROUTE",
            bg=WHITE,
            fg=NAVY,
            font=("Arial", 11, "bold")
        )
        selected.pack(fill="x", pady=7)

        self.selected_route_label = tk.Label(
            selected,
            text="No route selected",
            bg=WHITE,
            fg=DARK,
            font=("Arial", 10, "bold"),
            justify="left",
            anchor="w"
        )
        self.selected_route_label.pack(
            fill="x",
            padx=10,
            pady=10
        )

        # Current route status table
        route_frame = tk.LabelFrame(
            panel,
            text="CURRENT ROUTE STATUS",
            bg=WHITE,
            fg=NAVY,
            font=("Arial", 11, "bold")
        )
        route_frame.pack(
            fill="both",
            expand=True,
            pady=7
        )

        search_row = tk.Frame(
            route_frame,
            bg=WHITE
        )
        search_row.pack(
            fill="x",
            padx=5,
            pady=5
        )

        tk.Label(
            search_row,
            text="Search:",
            bg=WHITE,
            fg=DARK
        ).pack(side="left")

        self.search_var = tk.StringVar()

        search_entry = ttk.Entry(
            search_row,
            textvariable=self.search_var
        )
        search_entry.pack(
            side="left",
            fill="x",
            expand=True,
            padx=5
        )

        self.search_var.trace_add(
            "write",
            lambda *_: self.refresh_route_table()
        )

        columns = (
            "output",
            "output_name",
            "input",
            "input_name",
            "status"
        )

        self.route_tree = ttk.Treeview(
            route_frame,
            columns=columns,
            show="headings",
            height=12
        )

        headings = {
            "output": "OUTPUT",
            "output_name": "OUTPUT NAME",
            "input": "INPUT",
            "input_name": "INPUT NAME",
            "status": "STATUS"
        }

        widths = {
            "output": 100,
            "output_name": 220,
            "input": 100,
            "input_name": 220,
            "status": 120
        }

        for col in columns:

            self.route_tree.heading(
                col,
                text=headings[col]
            )

            self.route_tree.column(
                col,
                width=widths[col],
                minwidth=60,
                anchor="center"
            )

        self.route_tree.tag_configure(
            "routed",
            background="#e0f5e8",
            foreground="#126b3b"
        )

        self.route_tree.tag_configure(
            "unrouted",
            background="#fff0f0",
            foreground="#a32020"
        )

        self.route_tree.tag_configure(
            "selected",
            background="#ffe3a8",
            foreground="#603d00"
        )

        scrollbar = ttk.Scrollbar(
            route_frame,
            orient="vertical",
            command=self.route_tree.yview
        )

        self.route_tree.configure(
            yscrollcommand=scrollbar.set
        )

        self.route_tree.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(5, 0),
            pady=5
        )

        scrollbar.pack(
            side="right",
            fill="y",
            pady=5
        )

        self.route_tree.bind(
            "<<TreeviewSelect>>",
            self.on_table_select
        )

        # Activity log
        activity = tk.LabelFrame(
            panel,
            text="ROUTING ACTIVITY LOG",
            bg=WHITE,
            fg=NAVY,
            font=("Arial", 11, "bold")
        )
        activity.pack(
            fill="both",
            expand=True,
            pady=7
        )

        self.activity_text = tk.Text(
            activity,
            height=8,
            wrap="word",
            font=("Consolas", 9),
            bg="#f7f9fc",
            fg=DARK,
            state="disabled"
        )

        self.activity_text.pack(
            fill="both",
            expand=True,
            padx=5,
            pady=5
        )

        # Auto schedule demo
        schedule = tk.LabelFrame(
            panel,
            text="AUTO SCHEDULE - DEMO",
            bg=WHITE,
            fg=NAVY,
            font=("Arial", 11, "bold")
        )
        schedule.pack(
            fill="x",
            pady=7
        )

        schedule_row = tk.Frame(
            schedule,
            bg=WHITE
        )
        schedule_row.pack(
            fill="x",
            padx=8,
            pady=6
        )

        tk.Label(
            schedule_row,
            text="Time (HH:MM):",
            bg=WHITE
        ).pack(side="left")

        self.schedule_entry = ttk.Entry(
            schedule_row,
            width=10
        )

        self.schedule_entry.insert(0, "18:00")

        self.schedule_entry.pack(
            side="left",
            padx=5
        )

        tk.Button(
            schedule_row,
            text="Set Schedule",
            bg=BLUE,
            fg=WHITE,
            command=self.set_schedule
        ).pack(
            side="left",
            padx=5
        )

        self.schedule_label = tk.Label(
            schedule,
            text="No schedule configured",
            bg=WHITE,
            fg=GREY,
            font=("Arial", 9)
        )
        self.schedule_label.pack(pady=(0, 6))

        tk.Label(
            schedule,
            text="Demo only: no automatic route switching.",
            bg=WHITE,
            fg=RED,
            font=("Arial", 8, "italic")
        ).pack(pady=(0, 5))

    # -----------------------------------------------------
    # V3.0 RF INPUT MONITORING
    # -----------------------------------------------------

    def build_rf_monitor_tabs(self):
        self.rf_monitor_tab = tk.Frame(self.notebook, bg=PALE)
        self.rf_alarm_tab = tk.Frame(self.notebook, bg=PALE)
        self.rf_history_tab = tk.Frame(self.notebook, bg=PALE)
        self.rf_settings_tab = tk.Frame(self.notebook, bg=PALE)
        self.notebook.add(self.rf_monitor_tab, text="RF Monitor")
        self.notebook.add(self.rf_alarm_tab, text="RF Alarms")
        self.notebook.add(self.rf_history_tab, text="RF History")
        self.notebook.add(self.rf_settings_tab, text="RF Settings")
        self._build_rf_monitor_page()
        self._build_rf_alarm_page()
        self._build_rf_history_page()
        self._build_rf_settings_page()

    def _build_rf_monitor_page(self):
        page = self.rf_monitor_tab
        header = tk.Frame(page, bg=NAVY, padx=14, pady=10)
        header.pack(fill="x")
        tk.Label(header, text="16-CHANNEL RF INPUT POWER MONITOR",
                 bg=NAVY, fg=WHITE, font=("Arial", 15, "bold")).pack(side="left")
        self.rf_mode_badge = tk.Label(header, text="SIMULATION DATA",
                                      bg=ORANGE, fg=DARK,
                                      font=("Arial", 10, "bold"), padx=10, pady=5)
        self.rf_mode_badge.pack(side="right")

        summary = tk.Frame(page, bg=PALE)
        summary.pack(fill="x", padx=12, pady=10)
        self.rf_summary_labels = {}
        for title, key, initial, color in [
            ("DEVICE", "device", self.rf_device_ip, BLUE),
            ("INPUTS", "inputs", "16", NAVY),
            ("ACTIVE", "active", "—", GREEN),
            ("ALARMS", "alarms", "—", RED),
            ("LAST UPDATE", "updated", "Waiting", GREY)]:
            card = tk.Frame(summary, bg=WHITE, bd=1, relief="solid", padx=10, pady=6)
            card.pack(side="left", fill="x", expand=True, padx=3)
            tk.Label(card, text=title, bg=WHITE, fg=GREY,
                     font=("Arial", 8, "bold")).pack()
            val = tk.Label(card, text=initial, bg=WHITE, fg=color,
                           font=("Arial", 11, "bold"))
            val.pack()
            self.rf_summary_labels[key] = val

        controls = tk.Frame(page, bg=PALE)
        controls.pack(fill="x", padx=15, pady=(0, 7))
        tk.Label(controls, text="Mode: SIMULATION (generated values only)",
                 bg=PALE, fg=ORANGE, font=("Arial", 9, "bold")).pack(side="left")
        self.rf_pause_button = tk.Button(
            controls, text="Pause Monitor", bg=ORANGE, fg=DARK,
            command=self.toggle_rf_monitor)
        self.rf_pause_button.pack(side="right", padx=4)
        tk.Button(controls, text="Refresh Simulation", bg=BLUE, fg=WHITE,
                  command=self.refresh_rf_simulation).pack(side="right", padx=4)
        tk.Button(controls, text="View Alarms",
                  command=lambda: self.notebook.select(self.rf_alarm_tab)).pack(side="right", padx=4)

        grid = tk.Frame(page, bg=PALE)
        grid.pack(fill="both", expand=True, padx=12, pady=5)
        self.rf_input_cards = []
        for idx in range(TOTAL_PORTS):
            card = tk.Frame(grid, bg=WHITE, bd=1, relief="solid", padx=9, pady=8)
            card.grid(row=idx // 4, column=idx % 4, sticky="nsew", padx=5, pady=5)
            tk.Label(card, text=f"INPUT {idx + 1:02d}", bg=WHITE, fg=NAVY,
                     font=("Arial", 10, "bold")).pack(anchor="w")
            power = tk.Label(card, text="— dBm", bg=WHITE, fg=GREY,
                             font=("Consolas", 19, "bold"))
            power.pack(anchor="w", pady=(5, 1))
            state = tk.Label(card, text="WAITING", bg=WHITE, fg=GREY,
                             font=("Arial", 9, "bold"))
            state.pack(anchor="w")
            meter = ttk.Progressbar(card, maximum=70, length=180, mode="determinate")
            meter.pack(fill="x", pady=(7, 2))
            tk.Label(card, text="RF POWER", bg=WHITE, fg=GREY,
                     font=("Arial", 7)).pack(anchor="w")
            self.rf_input_cards.append({"power": power, "state": state, "meter": meter})
        for col in range(4):
            grid.columnconfigure(col, weight=1)
        for row in range(4):
            grid.rowconfigure(row, weight=1)
        tk.Label(page,
                 text="SIMULATED VALUES ONLY — no RF measurements are being read from the router. "
                      "Live SNMP is disabled pending the correct Evertz MIB/OIDs.",
                 bg="#fff2d5", fg="#765000", font=("Arial", 9, "bold"),
                 padx=8, pady=7, wraplength=1200).pack(fill="x", padx=12, pady=8)

    def _build_rf_alarm_page(self):
        page = self.rf_alarm_tab
        tk.Label(page, text="RF INPUT ALARMS", bg=PALE, fg=NAVY,
                 font=("Arial", 16, "bold")).pack(anchor="w", padx=15, pady=12)
        bar = tk.Frame(page, bg=PALE)
        bar.pack(fill="x", padx=15)
        self.rf_alarm_count_label = tk.Label(bar, text="No alarm events",
                                             bg=PALE, fg=GREEN,
                                             font=("Arial", 11, "bold"))
        self.rf_alarm_count_label.pack(side="left")
        ttk.Button(bar, text="Export Alarm CSV",
                   command=self.export_rf_alarms).pack(side="right", padx=4)
        ttk.Button(bar, text="Acknowledge Selected",
                   command=self.acknowledge_selected_rf_alarm).pack(side="right", padx=4)
        ttk.Button(bar, text="Clear Alarm History",
                   command=self.clear_rf_alarms).pack(side="right", padx=4)
        cols = ("time", "input", "reading", "condition", "source", "ack")
        self.rf_alarm_tree = ttk.Treeview(page, columns=cols, show="headings", height=20)
        for col, label, width in [
            ("time", "TIME", 180), ("input", "INPUT", 100),
            ("reading", "RF POWER", 120), ("condition", "ALARM", 180),
            ("source", "DATA SOURCE", 150), ("ack", "ACKNOWLEDGEMENT", 140)]:
            self.rf_alarm_tree.heading(col, text=label)
            self.rf_alarm_tree.column(col, width=width, anchor="center")
        self.rf_alarm_tree.tag_configure("alarm", background="#ffe5e5", foreground="#9b1c1c")
        self.rf_alarm_tree.tag_configure("acknowledged", background="#e8f4ea", foreground="#315b3b")
        self.rf_alarm_tree.pack(fill="both", expand=True, padx=15, pady=10)

    def _build_rf_history_page(self):
        page = self.rf_history_tab
        tk.Label(page, text="RF POWER HISTORY", bg=PALE, fg=NAVY,
                 font=("Arial", 16, "bold")).pack(anchor="w", padx=15, pady=12)
        tk.Label(page, text="Recent samples are held in memory during this session. "
                 "Recent samples are retained in memory for this session.",
                 bg=PALE, fg=GREY).pack(anchor="w", padx=15)
        bar = tk.Frame(page, bg=PALE)
        bar.pack(fill="x", padx=15, pady=8)
        ttk.Button(bar, text="Clear History",
                   command=self.clear_rf_history).pack(side="right", padx=4)
        ttk.Button(bar, text="Export RF History CSV",
                   command=self.export_rf_history).pack(side="right")
        cols = ("time", "input", "power", "state", "source")
        self.rf_history_tree = ttk.Treeview(page, columns=cols, show="headings", height=22)
        for col, label, width in [
            ("time", "TIMESTAMP", 190), ("input", "INPUT", 100),
            ("power", "RF POWER (dBm)", 140), ("state", "STATUS", 130),
            ("source", "SOURCE", 140)]:
            self.rf_history_tree.heading(col, text=label)
            self.rf_history_tree.column(col, width=width, anchor="center")
        self.rf_history_tree.pack(fill="both", expand=True, padx=15, pady=8)

    def _build_rf_settings_page(self):
        page = self.rf_settings_tab
        tk.Label(page, text="RF MONITOR CONFIGURATION", bg=PALE, fg=NAVY,
                 font=("Arial", 16, "bold")).pack(anchor="w", padx=15, pady=12)
        panel = tk.LabelFrame(page, text="Device / SNMP", bg=WHITE, fg=NAVY,
                              padx=14, pady=12, font=("Arial", 10, "bold"))
        panel.pack(fill="x", padx=15, pady=8)
        tk.Label(panel, text="Router IP address:", bg=WHITE).grid(row=0, column=0, sticky="w", pady=6)
        self.rf_ip_entry = ttk.Entry(panel, width=24)
        self.rf_ip_entry.insert(0, self.rf_device_ip)
        self.rf_ip_entry.grid(row=0, column=1, sticky="w", padx=8)
        tk.Label(panel, text="SNMP version:", bg=WHITE).grid(row=1, column=0, sticky="w", pady=6)
        self.rf_snmp_version = tk.StringVar(value="SNMPv2c (planned)")
        ttk.Combobox(panel, textvariable=self.rf_snmp_version,
                     values=("SNMPv1 (planned)", "SNMPv2c (planned)", "SNMPv3 (planned)"),
                     state="readonly", width=22).grid(row=1, column=1, sticky="w", padx=8)
        tk.Label(panel, text="Polling interval (seconds):", bg=WHITE).grid(row=2, column=0, sticky="w", pady=6)
        self.rf_poll_entry = ttk.Entry(panel, width=10)
        self.rf_poll_entry.insert(0, "3")
        self.rf_poll_entry.grid(row=2, column=1, sticky="w", padx=8)
        tk.Label(panel, text="Low RF threshold (dBm):", bg=WHITE).grid(row=3, column=0, sticky="w", pady=6)
        self.rf_low_entry = ttk.Entry(panel, width=10)
        self.rf_low_entry.insert(0, str(self.rf_low_threshold))
        self.rf_low_entry.grid(row=3, column=1, sticky="w", padx=8)
        tk.Label(panel, text="High RF threshold (dBm):", bg=WHITE).grid(row=4, column=0, sticky="w", pady=6)
        self.rf_high_entry = ttk.Entry(panel, width=10)
        self.rf_high_entry.insert(0, str(self.rf_high_threshold))
        self.rf_high_entry.grid(row=4, column=1, sticky="w", padx=8)
        ttk.Button(panel, text="Save Settings",
                   command=self.save_rf_settings).grid(row=5, column=1, sticky="w", pady=10)
        tk.Label(page, text="LIVE SNMP STATUS: NOT CONFIGURED",
                 bg="#fff2d5", fg="#765000", font=("Arial", 11, "bold"),
                 padx=12, pady=10).pack(fill="x", padx=15, pady=8)
        tk.Label(page, text="No SNMP requests are sent in v3.2. Confirm the exact XRF1A "
                 "variant, firmware and official MIB/OID map before enabling live polling.",
                 bg=PALE, fg=GREY, wraplength=1000, justify="left").pack(anchor="w", padx=15)

    def load_rf_settings(self):
        """Load user RF settings; defaults are used if no settings file exists."""
        try:
            if self.rf_settings_path.exists():
                data = json.loads(self.rf_settings_path.read_text(encoding="utf-8"))
                ip = str(data.get("device_ip", self.rf_device_ip))
                parts = [int(part) for part in ip.split(".")]
                low = float(data.get("low_threshold", self.rf_low_threshold))
                high = float(data.get("high_threshold", self.rf_high_threshold))
                interval = float(data.get("poll_seconds", self.rf_poll_ms / 1000))
                if len(parts) == 4 and all(0 <= n <= 255 for n in parts):
                    if 1 <= interval <= 300 and low < high:
                        self.rf_device_ip = ip
                        self.rf_low_threshold = low
                        self.rf_high_threshold = high
                        self.rf_poll_ms = int(interval * 1000)
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            # Keep safe defaults if the settings file is missing or invalid.
            pass

    def save_rf_settings(self):
        ip = self.rf_ip_entry.get().strip()
        try:
            nums = [int(part) for part in ip.split(".")]
            if len(nums) != 4 or any(n < 0 or n > 255 for n in nums):
                raise ValueError
            interval = float(self.rf_poll_entry.get())
            low = float(self.rf_low_entry.get())
            high = float(self.rf_high_entry.get())
            if interval < 1 or interval > 300 or low >= high:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Settings",
                "Check IPv4 address, polling interval (1–300 seconds), "
                "and ensure low threshold is below high threshold.")
            return

        self.rf_device_ip = ip
        self.rf_poll_ms = int(interval * 1000)
        self.rf_low_threshold = low
        self.rf_high_threshold = high
        payload = {
            "device_ip": self.rf_device_ip,
            "poll_seconds": interval,
            "low_threshold": low,
            "high_threshold": high
        }
        try:
            self.rf_settings_path.write_text(
                json.dumps(payload, indent=2), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Settings Save Error",
                                 f"Settings were applied for this session but could not be saved:\\n{exc}")
            return

        self.rf_summary_labels["device"].config(text=ip)
        self.add_activity(f"RF settings saved for {ip}; poll={interval:g}s")
        self.status_label.config(text="RF monitor settings saved")
        self.rf_last_alarm_state.clear()
        self.refresh_rf_simulation()
        messagebox.showinfo("RF Settings", f"Settings saved to:\\n{self.rf_settings_path}")

    def refresh_rf_simulation(self):
        self.update_rf_monitor(force=True)

    def toggle_rf_monitor(self):
        self.rf_monitor_running = not self.rf_monitor_running
        if self.rf_monitor_running:
            self.rf_pause_button.config(text="Pause Monitor", bg=ORANGE, fg=DARK)
            self.rf_mode_badge.config(text="SIMULATION DATA", bg=ORANGE, fg=DARK)
            self.update_rf_monitor(force=True)
        else:
            if self.rf_after_id is not None:
                try:
                    self.root.after_cancel(self.rf_after_id)
                except tk.TclError:
                    pass
                self.rf_after_id = None
            self.rf_pause_button.config(text="Resume Monitor", bg=GREEN, fg=WHITE)
            self.rf_mode_badge.config(text="MONITOR PAUSED", bg=GREY, fg=WHITE)

    def clear_rf_history(self):
        self.rf_samples.clear()
        if hasattr(self, "rf_history_tree"):
            for item in self.rf_history_tree.get_children():
                self.rf_history_tree.delete(item)
        self.add_activity("RF history cleared")

    def update_rf_monitor(self, force=False):
        """Generate clearly labelled demo RF readings; no SNMP or hardware I/O."""
        if not self.rf_monitor_running and not force:
            return

        now = datetime.now()
        active = 0
        alarm_count = 0
        for idx, card in enumerate(self.rf_input_cards):
            power = round(random.uniform(-58.0, -28.0), 1)
            if idx in (2, 11) and random.random() < 0.18:
                power = round(random.uniform(-78.0, -67.0), 1)

            if power < self.rf_low_threshold:
                state, color, condition = "LOW RF", RED, "Below low threshold"
                alarm_count += 1
            elif power > self.rf_high_threshold:
                state, color, condition = "HIGH RF", RED, "Above high threshold"
                alarm_count += 1
            else:
                state, color, condition = "SIGNAL", GREEN, ""
                active += 1

            card["power"].config(text=f"{power:.1f} dBm", fg=color)
            card["state"].config(text=f"{state} • SIMULATED", fg=color)
            card["meter"]["value"] = max(0, min(70, power + 80))
            stamp = now.strftime("%Y-%m-%d %H:%M:%S")
            self.rf_samples.append({"time": stamp, "input": idx + 1,
                                    "power": power, "state": state,
                                    "source": "SIMULATION"})

            # Record an alarm only when an input enters a new alarm state.
            previous = self.rf_last_alarm_state.get(idx + 1, "")
            if condition and condition != previous:
                alarm = {"time": stamp, "input": idx + 1, "power": power,
                         "condition": condition, "source": "SIMULATION",
                         "acknowledged": False}
                self.rf_alarms.insert(0, alarm)
                self.rf_alarms = self.rf_alarms[:500]
                self._insert_rf_alarm(alarm)
            self.rf_last_alarm_state[idx + 1] = condition

            self.rf_history_tree.insert("", 0, values=(
                stamp, f"INPUT {idx+1:02d}", f"{power:.1f}", state, "SIMULATION"))

        self.rf_samples = self.rf_samples[-5000:]
        for item in self.rf_history_tree.get_children()[500:]:
            self.rf_history_tree.delete(item)
        self.rf_summary_labels["active"].config(text=str(active))
        self.rf_summary_labels["alarms"].config(
            text=str(alarm_count), fg=RED if alarm_count else GREEN)
        self.rf_summary_labels["updated"].config(text=now.strftime("%H:%M:%S"))
        self.update_rf_alarm_count()
        if self.rf_monitor_running:
            self.rf_after_id = self.root.after(self.rf_poll_ms, self.update_rf_monitor)

    def _insert_rf_alarm(self, alarm):
        ack_text = "ACKNOWLEDGED" if alarm.get("acknowledged", False) else "UNACKNOWLEDGED"
        tag = "acknowledged" if alarm.get("acknowledged", False) else "alarm"
        alarm["_tree_id"] = self.rf_alarm_tree.insert("", 0, values=(
            alarm["time"], f"INPUT {alarm['input']:02d}",
            f"{alarm['power']:.1f} dBm", alarm["condition"], alarm["source"], ack_text),
            tags=(tag,))

    def acknowledge_selected_rf_alarm(self):
        selected = self.rf_alarm_tree.selection()
        if not selected:
            messagebox.showinfo("Acknowledge Alarm", "Select one or more alarm events first.")
            return
        selected_ids = set(selected)
        for alarm in self.rf_alarms:
            if alarm.get("_tree_id") in selected_ids:
                alarm["acknowledged"] = True
                item_id = alarm["_tree_id"]
                values = list(self.rf_alarm_tree.item(item_id, "values"))
                values[-1] = "ACKNOWLEDGED"
                self.rf_alarm_tree.item(item_id, values=values, tags=("acknowledged",))
        self.update_rf_alarm_count()

    def update_rf_alarm_count(self):
        total = len(self.rf_alarms)
        unacked = sum(not item.get("acknowledged", False) for item in self.rf_alarms)
        label = f"{total} alarm events • {unacked} unacknowledged"
        self.rf_alarm_count_label.config(text=label, fg=RED if unacked else GREEN)

    def export_rf_alarms(self):
        if not self.rf_alarms:
            messagebox.showinfo("RF Alarms", "No alarm events have been recorded yet.")
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Export RF Alarms", defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")])
        if not path:
            return
        try:
            import csv
            with open(path, "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["Timestamp", "Input", "RF Power dBm", "Condition",
                                 "Source", "Acknowledged"])
                for item in self.rf_alarms:
                    writer.writerow([item["time"], item["input"], item["power"],
                                     item["condition"], item["source"],
                                     "Yes" if item.get("acknowledged", False) else "No"])
            messagebox.showinfo("Export Complete", f"RF alarms exported to:\n{path}")
        except OSError as exc:
            messagebox.showerror("Export Error", str(exc))

    def clear_rf_alarms(self):
        self.rf_alarms.clear()
        for item in self.rf_alarm_tree.get_children():
            self.rf_alarm_tree.delete(item)
        self.rf_alarm_count_label.config(text="No alarm events", fg=GREEN)

    def export_rf_history(self):
        if not self.rf_samples:
            messagebox.showinfo("RF History", "No RF samples have been recorded yet.")
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Export RF History", defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")])
        if not path:
            return
        try:
            import csv
            with open(path, "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["Timestamp", "Input", "RF Power dBm", "Status", "Source"])
                for item in self.rf_samples:
                    writer.writerow([item["time"], item["input"], item["power"],
                                     item["state"], item["source"]])
            messagebox.showinfo("Export Complete", f"RF history exported to:\n{path}")
        except OSError as exc:
            messagebox.showerror("Export Error", str(exc))

    # -----------------------------------------------------
    # MONITORING STAT CARDS
    # -----------------------------------------------------

    def make_stat_card(self, parent, title, value, color):

        card = tk.Frame(
            parent,
            bg=WHITE,
            bd=1,
            relief="solid"
        )

        card.pack(
            side="left",
            fill="both",
            expand=True,
            padx=3
        )

        tk.Label(
            card,
            text=title,
            bg=WHITE,
            fg=GREY,
            font=("Arial", 9, "bold")
        ).pack(pady=(7, 2))

        label = tk.Label(
            card,
            text=value,
            bg=WHITE,
            fg=color,
            font=("Arial", 13, "bold")
        )

        label.pack(pady=(0, 7))

        return label

    # -----------------------------------------------------
    # ROUTING SELECTION
    # -----------------------------------------------------

    def select_input(self, i):

        self.selected_input = i

        self.status_label.config(
            text=f"Selected {self.inputs[i]}"
        )

        self.refresh_all()

    def select_output(self, o):

        self.selected_input = None

        self.selected_output = o

        self.status_label.config(
            text=f"Selected {self.outputs[o]}"
        )

        self.refresh_all()

    # -----------------------------------------------------
    # TAKE / ROUTE WITH CONFIRMATION
    # -----------------------------------------------------

    def take_route(self):

        if self.selected_input is None:

            messagebox.showwarning(
                "Selection Required",
                "Please select an INPUT port."
            )
            return

        if self.selected_output is None:

            messagebox.showwarning(
                "Selection Required",
                "Please select an OUTPUT port."
            )
            return

        i = self.selected_input
        o = self.selected_output

        confirm = messagebox.askyesno(
            "Confirm Routing",
            f"Are you sure you want to connect:\n\n"
            f"OUTPUT {o+1} - {self.outputs[o]}\n\n"
            f"TO\n\n"
            f"INPUT {i+1} - {self.inputs[i]}?"
        )

        if not confirm:
            return

        self.routes[o] = i

        action = (
            f"{self.outputs[o]} connected to {self.inputs[i]}"
        )

        self.last_action = action
        self.add_activity(action)

        self.selected_input = None

        self.status_label.config(
            text=f"Route completed: OUT {o+1} -> IN {i+1}"
        )

        self.refresh_all()

    # -----------------------------------------------------
    # CANCEL SELECTION
    # -----------------------------------------------------

    def cancel_selection(self):

        self.selected_input = None
        self.selected_output = None

        self.status_label.config(
            text="Selection cancelled"
        )

        self.refresh_all()

    # -----------------------------------------------------
    # RENAME INPUT
    # -----------------------------------------------------

    def rename_input(self):

        if self.selected_input is None:

            messagebox.showwarning(
                "Select Input",
                "Please select an input port first."
            )
            return

        i = self.selected_input

        new_name = simpledialog.askstring(
            "Rename Input",
            f"Enter new name for INPUT {i+1}:",
            initialvalue=self.inputs[i],
            parent=self.root
        )

        if new_name and new_name.strip():

            old_name = self.inputs[i]
            self.inputs[i] = new_name.strip()

            self.add_activity(
                f"Input renamed: {old_name} -> {self.inputs[i]}"
            )

            self.refresh_all()

    # -----------------------------------------------------
    # RENAME OUTPUT
    # -----------------------------------------------------

    def rename_output(self):

        if self.selected_output is None:

            messagebox.showwarning(
                "Select Output",
                "Please select an output port first."
            )
            return

        o = self.selected_output

        new_name = simpledialog.askstring(
            "Rename Output",
            f"Enter new name for OUTPUT {o+1}:",
            initialvalue=self.outputs[o],
            parent=self.root
        )

        if new_name and new_name.strip():

            old_name = self.outputs[o]
            self.outputs[o] = new_name.strip()

            self.add_activity(
                f"Output renamed: {old_name} -> {self.outputs[o]}"
            )

            self.refresh_all()

    # -----------------------------------------------------
    # REFRESH PORTS AND ROUTING STATUS
    # -----------------------------------------------------

    def refresh_all(self):

        # INPUT PORTS

        for i, btn in enumerate(self.input_buttons):

            connected_outputs = [
                o + 1
                for o, inp in self.routes.items()
                if inp == i
            ]

            text = (
                f"IN {i+1}\n"
                f"{self.inputs[i]}\n"
                f"Used by: {len(connected_outputs)}"
            )

            if (
                self.selected_output is not None
                and self.routes.get(self.selected_output) == i
            ):

                color = GREEN

            elif self.selected_input == i:

                color = ORANGE

            else:

                color = BLUE

            btn.config(
                text=text,
                bg=color,
                fg=WHITE,
                activebackground=color
            )

        # OUTPUT PORTS

        for o, btn in enumerate(self.output_buttons):

            if o in self.routes:

                i = self.routes[o]

                text = (
                    f"OUT {o+1}\n"
                    f"{self.outputs[o]}\n"
                    f"IN {i+1}: {self.inputs[i]}"
                )

            else:

                text = (
                    f"OUT {o+1}\n"
                    f"{self.outputs[o]}\n"
                    f"NOT ROUTED"
                )

            if self.selected_output == o:

                color = RED

            elif o not in self.routes:

                color = GREY

            else:

                color = BLUE

            btn.config(
                text=text,
                bg=color,
                fg=WHITE,
                activebackground=color
            )

        # SELECTION INFORMATION

        if (
            self.selected_input is not None
            and self.selected_output is not None
        ):

            self.selection_label.config(
                text=(
                    f"{self.inputs[self.selected_input]} -> "
                    f"{self.outputs[self.selected_output]}"
                )
            )

        elif self.selected_output is not None:

            o = self.selected_output

            if o in self.routes:

                i = self.routes[o]

                self.selection_label.config(
                    text=(
                        f"{self.outputs[o]} is connected to "
                        f"{self.inputs[i]}"
                    )
                )

            else:

                self.selection_label.config(
                    text=f"{self.outputs[o]} is NOT ROUTED"
                )

        elif self.selected_input is not None:

            self.selection_label.config(
                text=f"Selected input: {self.inputs[self.selected_input]}"
            )

        else:

            self.selection_label.config(
                text="Select an input and an output"
            )

        self.update_monitoring()
        self.refresh_route_table()
        self.update_selected_route()

    # -----------------------------------------------------
    # CURRENT ROUTE STATUS TABLE
    # -----------------------------------------------------

    def refresh_route_table(self):

        if not hasattr(self, "route_tree"):
            return

        search = self.search_var.get().strip().lower()

        for item in self.route_tree.get_children():
            self.route_tree.delete(item)

        for o in range(TOTAL_PORTS):

            output_name = self.outputs[o]

            if o in self.routes:

                i = self.routes[o]

                input_name = self.inputs[i]
                input_display = f"IN {i+1}"
                status = "ROUTED"
                tag = "routed"

            else:

                input_name = "-"
                input_display = "-"
                status = "NOT ROUTED"
                tag = "unrouted"

            values = (
                f"OUT {o+1}",
                output_name,
                input_display,
                input_name,
                status
            )

            searchable = " ".join(
                str(v).lower() for v in values
            )

            if search and search not in searchable:
                continue

            if self.selected_output == o:
                tag = "selected"

            self.route_tree.insert(
                "",
                "end",
                iid=str(o),
                values=values,
                tags=(tag,)
            )

    # -----------------------------------------------------
    # TABLE OUTPUT SELECTION
    # -----------------------------------------------------

    def on_table_select(self, event):

        selection = self.route_tree.selection()

        if not selection:
            return

        try:
            o = int(selection[0])
        except ValueError:
            return

        self.selected_input = None
        self.selected_output = o

        self.status_label.config(
            text=f"Selected {self.outputs[o]}"
        )

        self.refresh_all()

    # -----------------------------------------------------
    # MONITORING COUNTERS
    # -----------------------------------------------------

    def update_monitoring(self):

        if not hasattr(self, "route_count_label"):
            return

        active = len(self.routes)
        unassigned = TOTAL_PORTS - active

        self.route_count_label.config(
            text=str(active)
        )

        self.unassigned_label.config(
            text=str(unassigned)
        )

        self.monitor_status_label.config(
            text=self.rf_mode
        )

    # -----------------------------------------------------
    # SELECTED ROUTE INFORMATION
    # -----------------------------------------------------

    def update_selected_route(self):

        if not hasattr(self, "selected_route_label"):
            return

        if self.selected_output is None:

            self.selected_route_label.config(
                text="No output selected"
            )
            return

        o = self.selected_output

        if o in self.routes:

            i = self.routes[o]

            details = (
                f"Output: OUT {o+1} - {self.outputs[o]}\n"
                f"Connected Input: IN {i+1} - {self.inputs[i]}\n"
                f"Route Status: ROUTED\n"
                f"Last Action: {self.last_action}"
            )

        else:

            details = (
                f"Output: OUT {o+1} - {self.outputs[o]}\n"
                f"Connected Input: NONE\n"
                f"Route Status: NOT ROUTED\n"
                f"Last Action: {self.last_action}"
            )

        self.selected_route_label.config(
            text=details
        )

    # -----------------------------------------------------
    # ROUTING ACTIVITY LOG
    # -----------------------------------------------------

    def add_activity(self, message):

        timestamp = datetime.now().strftime(
            "%d-%m-%Y %H:%M:%S"
        )

        entry = f"[{timestamp}] {message}"

        self.activity_log.insert(0, entry)
        self.activity_log = self.activity_log[:100]

        if hasattr(self, "activity_text"):

            self.activity_text.config(
                state="normal"
            )

            self.activity_text.delete(
                "1.0",
                "end"
            )

            self.activity_text.insert(
                "1.0",
                "\n".join(self.activity_log)
            )

            self.activity_text.config(
                state="disabled"
            )

    # -----------------------------------------------------
    # AUTO SCHEDULE DEMO
    # -----------------------------------------------------

    def set_schedule(self):

        value = self.schedule_entry.get().strip()

        try:

            datetime.strptime(
                value,
                "%H:%M"
            )

        except ValueError:

            messagebox.showerror(
                "Invalid Time",
                "Please enter time in HH:MM format."
            )
            return

        self.schedule_label.config(
            text=f"Demo schedule saved for {value}",
            fg=GREEN
        )

        self.add_activity(
            f"Demo schedule configured for {value}"
        )

    # -----------------------------------------------------
    # EXPORT ROUTING CONFIGURATION
    # -----------------------------------------------------

    def export_json(self):

        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export Router Configuration",
            defaultextension=".json",
            filetypes=[("JSON Files", "*.json")]
        )

        if not path:
            return

        data = {
            "device": "Evertz XRF1A",
            "mode": "SIMULATION ONLY",
            "exported_at": datetime.now().isoformat(),

            "inputs": {
                str(i + 1): self.inputs[i]
                for i in range(TOTAL_PORTS)
            },

            "outputs": {
                str(o + 1): self.outputs[o]
                for o in range(TOTAL_PORTS)
            },

            "routes": {
                str(o + 1): {
                    "input_number": i + 1,
                    "input_name": self.inputs[i],
                    "output_name": self.outputs[o],
                    "status": "ROUTED"
                }
                for o, i in self.routes.items()
            },

            "unassigned_outputs": [
                o + 1
                for o in range(TOTAL_PORTS)
                if o not in self.routes
            ],

            "activity_log": self.activity_log
        }

        try:

            with open(
                path,
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    data,
                    file,
                    indent=4
                )

            self.add_activity(
                f"Configuration exported: {Path(path).name}"
            )

            messagebox.showinfo(
                "Export Successful",
                f"Router configuration exported successfully.\n\n{path}"
            )

        except Exception as exc:

            messagebox.showerror(
                "Export Error",
                str(exc)
            )

    # -----------------------------------------------------
    # LIVE GMT AND IST CLOCKS
    # -----------------------------------------------------

    def update_clock(self):

        # Current UTC time
        gmt_now = datetime.now(timezone.utc)

        # Indian Standard Time = UTC + 05:30
        ist_now = gmt_now + timedelta(
            hours=5,
            minutes=30
        )

        # GMT display
        gmt_text = gmt_now.strftime(
            "%d-%m-%Y\n%H:%M:%S"
        )

        # IST display
        ist_text = ist_now.strftime(
            "%d-%m-%Y\n%H:%M:%S"
        )

        self.gmt_clock_label.config(
            text=gmt_text
        )

        self.ist_clock_label.config(
            text=ist_text
        )

        # Refresh every second
        self.root.after(
            1000,
            self.update_clock
        )


# ---------------------------------------------------------
# APPLICATION START
# ---------------------------------------------------------

if __name__ == "__main__":

    root = tk.Tk()

    app = RouterController(root)

    root.mainloop()
