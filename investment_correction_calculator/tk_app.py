
# tk_app.py
# Local no-dependency UI for the Investment Transaction Correction Calculator
# Uses only the Python standard library (tkinter) + engine.py in the same folder.
# Run with: python tk_app.py

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from decimal import Decimal
from engine import normalize_table, propose_corrections, compute_pnl, summarize_by_instrument

COLUMNS = ["Bought/Sold","Instrument Name","Date","Units","Price","Value"]

class SectionFrame(ttk.LabelFrame):
    def __init__(self, master, title):
        super().__init__(master, text=title, padding=(8,8,8,8))
        self.rows = []  # list[dict]
        self.tree = ttk.Treeview(self, columns=COLUMNS, show="headings", height=6)
        for col in COLUMNS:
            self.tree.heading(col, text=col)
            width = 120 if col != "Instrument Name" else 180
            self.tree.column(col, width=width, anchor="center")
        yscroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=yscroll.set)
        self.tree.grid(row=0, column=0, columnspan=4, sticky="nsew")
        yscroll.grid(row=0, column=4, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        add_btn = ttk.Button(self, text="Add Row", command=self.add_row_dialog)
        edit_btn = ttk.Button(self, text="Edit Selected", command=self.edit_selected)
        del_btn = ttk.Button(self, text="Delete Selected", command=self.delete_selected)
        clr_btn = ttk.Button(self, text="Clear", command=self.clear_all)
        add_btn.grid(row=1, column=0, padx=2, pady=6, sticky="w")
        edit_btn.grid(row=1, column=1, padx=2, pady=6, sticky="w")
        del_btn.grid(row=1, column=2, padx=2, pady=6, sticky="w")
        clr_btn.grid(row=1, column=3, padx=2, pady=6, sticky="e")

        self.tree.bind("<Double-1>", lambda e: self.edit_selected())

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for r in self.rows:
            values = [r.get(c, "") for c in COLUMNS]
            self.tree.insert("", "end", values=values)

    def clear_all(self):
        self.rows = []
        self.refresh()

    def add_row_dialog(self, preset=None, index=None):
        RowDialog(self, title="Add Row" if index is None else "Edit Row", preset=preset, index=index)

    def edit_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Edit", "Select a row to edit.")
            return
        idx = self.tree.index(sel[0])
        self.add_row_dialog(preset=self.rows[idx], index=idx)

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Delete", "Select a row to delete.")
            return
        idx = self.tree.index(sel[0])
        del self.rows[idx]
        self.refresh()

    def to_records(self):
        return list(self.rows)

class RowDialog(tk.Toplevel):
    def __init__(self, section: SectionFrame, title="Row", preset=None, index=None):
        super().__init__(section)
        self.section = section
        self.index = index
        self.title(title)
        self.resizable(False, False)
        self.transient(section)
        self.grab_set()

        # Inputs
        ttk.Label(self, text="Bought/Sold").grid(row=0, column=0, sticky="e", padx=6, pady=4)
        side_var = tk.StringVar(value=(preset or {}).get("Bought/Sold", "Buy"))
        side_combo = ttk.Combobox(self, textvariable=side_var, values=["Buy","Sell"], state="readonly", width=10)
        side_combo.grid(row=0, column=1, sticky="w", padx=6, pady=4)

        ttk.Label(self, text="Instrument Name").grid(row=1, column=0, sticky="e", padx=6, pady=4)
        inst_var = tk.StringVar(value=(preset or {}).get("Instrument Name",""))
        inst_entry = ttk.Entry(self, textvariable=inst_var, width=30)
        inst_entry.grid(row=1, column=1, sticky="w", padx=6, pady=4)

        ttk.Label(self, text="Date (YYYY-MM-DD)").grid(row=2, column=0, sticky="e", padx=6, pady=4)
        date_var = tk.StringVar(value=(preset or {}).get("Date",""))
        date_entry = ttk.Entry(self, textvariable=date_var, width=15)
        date_entry.grid(row=2, column=1, sticky="w", padx=6, pady=4)

        ttk.Label(self, text="Units").grid(row=3, column=0, sticky="e", padx=6, pady=4)
        units_var = tk.StringVar(value=str((preset or {}).get("Units","")))
        units_entry = ttk.Entry(self, textvariable=units_var, width=18)
        units_entry.grid(row=3, column=1, sticky="w", padx=6, pady=4)

        ttk.Label(self, text="Price").grid(row=4, column=0, sticky="e", padx=6, pady=4)
        price_var = tk.StringVar(value=str((preset or {}).get("Price","")))
        price_entry = ttk.Entry(self, textvariable=price_var, width=18)
        price_entry.grid(row=4, column=1, sticky="w", padx=6, pady=4)

        ttk.Label(self, text="Value").grid(row=5, column=0, sticky="e", padx=6, pady=4)
        value_var = tk.StringVar(value=str((preset or {}).get("Value","")))
        value_entry = ttk.Entry(self, textvariable=value_var, width=18)
        value_entry.grid(row=5, column=1, sticky="w", padx=6, pady=4)

        help_lbl = ttk.Label(self, text="Tip: Provide Units + (Price or Value). The other will be computed.", foreground="#555")
        help_lbl.grid(row=6, column=0, columnspan=2, padx=6, pady=(0,6))

        btn_row = ttk.Frame(self)
        btn_row.grid(row=7, column=0, columnspan=2, pady=8)
        ttk.Button(btn_row, text="Save", command=lambda: self._save(side_var.get(), inst_var.get(), date_var.get(), units_var.get(), price_var.get(), value_var.get())).grid(row=0, column=0, padx=6)
        ttk.Button(btn_row, text="Cancel", command=self.destroy).grid(row=0, column=1, padx=6)

        self.bind("<Return>", lambda e: self._save(side_var.get(), inst_var.get(), date_var.get(), units_var.get(), price_var.get(), value_var.get()))
        self.bind("<Escape>", lambda e: self.destroy())
        inst_entry.focus_set()

    def _save(self, side, inst, date, units, price, value):
        def to_dec(s):
            s = (s or "").strip()
            if s == "":
                return None
            return Decimal(s)
        try:
            if not inst:
                raise ValueError("Instrument Name is required.")
            if not side:
                raise ValueError("Bought/Sold is required.")
            u = to_dec(units)
            if u is None:
                raise ValueError("Units is required.")
            p = to_dec(price)
            v = to_dec(value)
            if p is None and v is None:
                raise ValueError("Provide Price or Value.")

            if p is None and v is not None:
                p = (v / u) if u != 0 else Decimal("0")
            if v is None and p is not None:
                v = (u * p)

            row = {
                "Bought/Sold": "Buy" if str(side).lower().startswith("b") else "Sell",
                "Instrument Name": inst,
                "Date": date,
                "Units": f"{u.normalize()}",
                "Price": f"{p.normalize()}",
                "Value": f"{v.quantize(Decimal('0.01'))}"
            }
            if self.index is None:
                self.section.rows.append(row)
            else:
                self.section.rows[self.index] = row
            self.section.refresh()
            self.destroy()
        except Exception as e:
            messagebox.showerror("Invalid input", str(e))

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Investment Transaction Correction Calculator — (No-Dependency UI)")
        self.geometry("1100x780")
        self.minsize(980, 720)

        # Sections
        self.happened = SectionFrame(self, "What has happened")
        self.should = SectionFrame(self, "What should have happened")
        self.corrections = SectionFrame(self, "Corrective Action")
        self.happened.grid(row=0, column=0, padx=10, pady=8, sticky="nsew")
        self.should.grid(row=0, column=1, padx=10, pady=8, sticky="nsew")
        self.corrections.grid(row=1, column=0, columnspan=2, padx=10, pady=8, sticky="nsew")

        # Buttons row
        btns = ttk.Frame(self)
        btns.grid(row=2, column=0, columnspan=2, sticky="ew", padx=10, pady=(0,8))
        ttk.Button(btns, text="Auto-generate corrective legs from unit differences", command=self.autogen_corrections).pack(side="left", padx=6)
        ttk.Button(btns, text="Compute Estimated Profit / Loss", command=self.compute).pack(side="left", padx=6)
        ttk.Button(btns, text="Export Summary CSV", command=self.export_summary).pack(side="left", padx=6)

        # Summary frame
        self.summary_frame = ttk.LabelFrame(self, text="By-instrument summary", padding=(8,8,8,8))
        self.summary_frame.grid(row=3, column=0, columnspan=2, padx=10, pady=8, sticky="nsew")
        self.summary_tree = ttk.Treeview(self.summary_frame, show="headings", height=8)
        self.summary_scroll = ttk.Scrollbar(self.summary_frame, orient="vertical", command=self.summary_tree.yview)
        self.summary_tree.configure(yscrollcommand=self.summary_scroll.set)
        self.summary_tree.grid(row=0, column=0, sticky="nsew")
        self.summary_scroll.grid(row=0, column=1, sticky="ns")
        self.summary_frame.rowconfigure(0, weight=1)
        self.summary_frame.columnconfigure(0, weight=1)

        # P/L frame
        self.pnl_frame = ttk.LabelFrame(self, text="Cash flow & P/L", padding=(8,8,8,8))
        self.pnl_frame.grid(row=4, column=0, columnspan=2, padx=10, pady=8, sticky="ew")
        self.pnl_vars = {
            "cashflow_happened": tk.StringVar(value="+0.00"),
            "cashflow_should": tk.StringVar(value="+0.00"),
            "cashflow_corrections": tk.StringVar(value="+0.00"),
            "pnl_total": tk.StringVar(value="+0.00"),
            "pnl_is_partial": tk.StringVar(value="No")
        }
        r = ttk.Frame(self.pnl_frame)
        r.pack(fill="x")
        ttk.Label(r, text="Cash Flow — Happened:").grid(row=0, column=0, sticky="w", padx=6, pady=2)
        ttk.Label(r, textvariable=self.pnl_vars["cashflow_happened"]).grid(row=0, column=1, sticky="w")
        ttk.Label(r, text="Cash Flow — Should:").grid(row=0, column=2, sticky="w", padx=(18,6))
        ttk.Label(r, textvariable=self.pnl_vars["cashflow_should"]).grid(row=0, column=3, sticky="w")
        ttk.Label(r, text="Cash Flow — Corrections:").grid(row=1, column=0, sticky="w", padx=6, pady=2)
        ttk.Label(r, textvariable=self.pnl_vars["cashflow_corrections"]).grid(row=1, column=1, sticky="w")
        ttk.Label(r, text="Estimated P/L:").grid(row=1, column=2, sticky="w", padx=(18,6))
        ttk.Label(r, textvariable=self.pnl_vars["pnl_total"]).grid(row=1, column=3, sticky="w")
        ttk.Label(r, text="P/L Partial (missing corrective prices?):").grid(row=2, column=0, sticky="w", padx=6, pady=2)
        ttk.Label(r, textvariable=self.pnl_vars["pnl_is_partial"]).grid(row=2, column=1, sticky="w")

        # Weights
        self.rowconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self.rowconfigure(3, weight=2)

        # storage for last summary (for export)
        self._last_summary = []

    def autogen_corrections(self):
        try:
            h = normalize_table(self.happened.to_records())
            s = normalize_table(self.should.to_records())
            corrections = propose_corrections(h, s)
            # Replace corrections table
            self.corrections.rows = [{
                "Bought/Sold": c.side,
                "Instrument Name": c.instrument,
                "Date": "",
                "Units": f"{c.units.normalize()}",
                "Price": "0",
                "Value": "0.00"
            } for c in corrections] or []
            self.corrections.refresh()
            if not corrections:
                messagebox.showinfo("Corrective Action", "Units already aligned. No corrective units required. You may still need a price-only cash adjustment.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not generate corrections: {e}")

    def compute(self):
        try:
            h = normalize_table(self.happened.to_records())
            s = normalize_table(self.should.to_records())
            c = normalize_table(self.corrections.to_records())
            summary = summarize_by_instrument(h, s, c)
            self._last_summary = summary

            # Render summary headers dynamically
            cols = list(summary[0].keys()) if summary else ["Msg"]
            self.summary_tree["columns"] = cols
            for col in cols:
                self.summary_tree.heading(col, text=col)
                self.summary_tree.column(col, width=160, anchor="center")
            self.summary_tree.delete(*self.summary_tree.get_children())
            if summary:
                for row in summary:
                    self.summary_tree.insert("", "end", values=[row.get(k,"") for k in cols])
            else:
                self.summary_tree.insert("", "end", values=["No instruments"])

            pnl = compute_pnl(h, s, c)
            self.pnl_vars["cashflow_happened"].set(f"{pnl['cashflow_happened']:+,.2f}")
            self.pnl_vars["cashflow_should"].set(f"{pnl['cashflow_should']:+,.2f}")
            self.pnl_vars["cashflow_corrections"].set(f"{pnl['cashflow_corrections']:+,.2f}")
            self.pnl_vars["pnl_total"].set(f"{pnl['pnl_total']:+,.2f}")
            self.pnl_vars["pnl_is_partial"].set("Yes" if pnl['pnl_is_partial'] == 1 else "No")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to compute P/L: {e}")

    def export_summary(self):
        if not self._last_summary:
            messagebox.showinfo("Export", "Nothing to export. Compute first.")
            return
        path = filedialog.asksaveasfilename(
            title="Save summary CSV",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")]
        )
        if not path:
            return
        try:
            import csv
            keys = list(self._last_summary[0].keys())
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=keys)
                w.writeheader()
                for row in self._last_summary:
                    w.writerow(row)
            messagebox.showinfo("Export", f"Saved: {path}")
        except Exception as e:
            messagebox.showerror("Export failed", str(e))

if __name__ == "__main__":
    App().mainloop()
