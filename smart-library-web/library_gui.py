# ======================== library_gui.py ========================
import ttkbootstrap as tb
from ttkbootstrap import Style
from tkinter import messagebox
from datetime import datetime, timedelta
from database import Database

class LibraryApp:
    DATE_FORMAT = "%d-%m-%Y"

    def __init__(self):
        self.db = Database()
        self.win = tb.Window(themename="flatly")
        self.win.title("Smart Library System")
        self.win.geometry("950x600")

        # Title Label
        tb.Label(self.win, text="Smart Library System", font=("Arial", 24, "bold")).pack(pady=10)

        # Top Frame for Entry
        frm = tb.Frame(self.win)
        frm.pack(fill="x", padx=10, pady=5)

        # Entries
        tb.Label(frm, text="Book ID:").grid(row=0, column=0, padx=5, pady=3, sticky="w")
        self.entry_id = tb.Entry(frm, width=15)
        self.entry_id.grid(row=0, column=1, padx=5, pady=3)

        tb.Label(frm, text="Title:").grid(row=0, column=2, padx=5, pady=3, sticky="w")
        self.entry_title = tb.Entry(frm, width=30)
        self.entry_title.grid(row=0, column=3, padx=5, pady=3)

        tb.Label(frm, text="Author:").grid(row=0, column=4, padx=5, pady=3, sticky="w")
        self.entry_author = tb.Entry(frm, width=25)
        self.entry_author.grid(row=0, column=5, padx=5, pady=3)

        # Buttons Frame
        btn_frame = tb.Frame(self.win)
        btn_frame.pack(fill="x", padx=10, pady=5)

        tb.Button(btn_frame, text="Add Book", bootstyle="success", command=self.add_book).pack(side="left", padx=5)
        tb.Button(btn_frame, text="Update Book", bootstyle="info", command=self.update_book).pack(side="left", padx=5)
        tb.Button(btn_frame, text="Delete Book", bootstyle="danger", command=self.delete_book).pack(side="left", padx=5)
        tb.Label(btn_frame, text="Search:").pack(side="left", padx=5)
        self.entry_search = tb.Entry(btn_frame, width=25)
        self.entry_search.pack(side="left", padx=5)
        tb.Button(btn_frame, text="Go", bootstyle="primary", command=self.search_books).pack(side="left", padx=5)
        tb.Button(btn_frame, text="Show All", bootstyle="secondary", command=self.load_table).pack(side="left", padx=5)

        # Issue / Return Frame
        issue_frame = tb.Labelframe(self.win, text="Issue / Return", padding=10)
        issue_frame.pack(fill="x", padx=10, pady=5)

        tb.Label(issue_frame, text="Issue to:").grid(row=0, column=0, padx=5, pady=3, sticky="w")
        self.entry_issue_to = tb.Entry(issue_frame, width=25)
        self.entry_issue_to.grid(row=0, column=1, padx=5, pady=3)

        tb.Label(issue_frame, text="Days to return:").grid(row=0, column=2, padx=5, pady=3, sticky="w")
        self.spin_days = tb.Spinbox(issue_frame, from_=1, to=60, width=5)
        self.spin_days.set(14)
        self.spin_days.grid(row=0, column=3, padx=5, pady=3)

        tb.Button(issue_frame, text="Issue Book", bootstyle="warning", command=self.issue_book).grid(row=0, column=4, padx=5)
        tb.Button(issue_frame, text="Return Book", bootstyle="dark", command=self.return_book).grid(row=0, column=5, padx=5)

        # Table Frame
        table_frame = tb.Frame(self.win)
        table_frame.pack(fill="both", expand=True, padx=10, pady=5)

        columns = ("book_id", "title", "author", "available", "issued_to", "issue_date", "due_date")
        self.tree = tb.Treeview(table_frame, columns=columns, show="headings")
        headings = ["Book ID", "Title", "Author", "Available", "Issued To", "Issue Date", "Due Date"]
        for col, hd in zip(columns, headings):
            self.tree.heading(col, text=hd)
            self.tree.column(col, width=120 if col in ['book_id','available'] else 200, anchor="center")
        
        # Add scrollbar
        scrollbar = tb.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", self.on_row_select)

        self.load_table()
        self.win.mainloop()

    # ---------------- Functions ---------------- #
    def add_book(self):
        bid = self.entry_id.get().strip()
        title = self.entry_title.get().strip()
        author = self.entry_author.get().strip()
        if not (bid and title and author):
            messagebox.showwarning("Error", "Fill all fields")
            return
        ok, msg = self.db.add_book(bid, title, author)
        if ok:
            messagebox.showinfo("Success", msg)
            self.clear_form()
            self.load_table()
        else:
            messagebox.showerror("Error", msg)

    def update_book(self):
        bid = self.entry_id.get().strip()
        title = self.entry_title.get().strip()
        author = self.entry_author.get().strip()
        if not bid:
            messagebox.showwarning("Error", "Select Book ID")
            return
        if self.db.update_book(bid, title, author):
            messagebox.showinfo("Success", "Book updated")
            self.clear_form()
            self.load_table()
        else:
            messagebox.showerror("Error", "Book not found")

    def delete_book(self):
        bid = self.entry_id.get().strip()
        if not bid:
            messagebox.showwarning("Error", "Select Book ID")
            return
        if self.db.delete_book(bid):
            messagebox.showinfo("Success", "Book deleted")
            self.clear_form()
            self.load_table()
        else:
            messagebox.showerror("Error", "Book not found")

    def search_books(self):
        kw = self.entry_search.get().strip()
        rows = self.db.search_books(kw)
        self.populate_table(rows)

    def load_table(self):
        rows = self.db.get_books()
        self.populate_table(rows)

    def populate_table(self, rows):
        for i in self.tree.get_children():
            self.tree.delete(i)
        for r in rows:
            self.tree.insert("", "end", values=r)

    def clear_form(self):
        self.entry_id.delete(0, "end")
        self.entry_title.delete(0, "end")
        self.entry_author.delete(0, "end")
        self.entry_issue_to.delete(0, "end")
        self.spin_days.set(14)

    def on_row_select(self, event):
        sel = self.tree.focus()
        if sel:
            values = self.tree.item(sel, "values")
            if len(values) >= 3:
                self.entry_id.delete(0,"end")
                self.entry_id.insert(0, values[0])
                self.entry_title.delete(0,"end")
                self.entry_title.insert(0, values[1])
                self.entry_author.delete(0,"end")
                self.entry_author.insert(0, values[2])

    def issue_book(self):
        bid = self.entry_id.get().strip()
        person = self.entry_issue_to.get().strip()
        days = self.spin_days.get()
        if not (bid and person):
            messagebox.showwarning("Error", "Select book and enter name")
            return
        issue_date = datetime.now().strftime(self.DATE_FORMAT)
        due_date = (datetime.now() + timedelta(days=int(days))).strftime(self.DATE_FORMAT)
        ok, msg = self.db.issue_book(bid, person, issue_date, due_date)
        if ok:
            messagebox.showinfo("Success", msg)
            self.clear_form()
            self.load_table()
        else:
            messagebox.showerror("Error", msg)

    def return_book(self):
        bid = self.entry_id.get().strip()
        if not bid:
            messagebox.showwarning("Error", "Select book")
            return
        ok, msg = self.db.return_book(bid)
        if ok:
            messagebox.showinfo("Success", msg)
            self.clear_form()
            self.load_table()
        else:
            messagebox.showerror("Error", msg)

# ---------------- Run App ---------------- #
if __name__ == "__main__":
    LibraryApp()