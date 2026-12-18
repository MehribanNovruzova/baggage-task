from flask import Flask, request, redirect, render_template_string
import sqlite3

app = Flask(__name__)
DB = "reports.db"

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

# Create the reports table
with db() as con:
    con.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            passenger_name TEXT NOT NULL,
            flight_number TEXT NOT NULL,
            bag_description TEXT NOT NULL,
            date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Open'
        )
    """)

NAV = """
<style>
  body { font-family: Arial, sans-serif; background: #f0f4f8; color: #222;
         max-width: 700px; margin: 30px auto; padding: 0 16px; }
  nav { background: #1e3a5f; padding: 14px 20px; border-radius: 10px; margin-bottom: 24px; }
  nav a { color: white; text-decoration: none; margin-right: 20px; font-weight: bold; }
  nav a:hover { text-decoration: underline; }
  h2 { color: #1e3a5f; }
  input, select { padding: 9px 12px; border: 1px solid #c5cfdb; border-radius: 8px;
                  font-size: 15px; }
  button { padding: 9px 16px; background: #2d7ff9; color: white; border: none;
           border-radius: 8px; font-size: 15px; cursor: pointer; }
  button:hover { background: #1a66d6; }
  ul { list-style: none; padding: 0; }
  li { background: white; padding: 12px 16px; margin: 8px 0; border-radius: 10px;
       box-shadow: 0 1px 4px rgba(0,0,0,.1); display: flex;
       justify-content: space-between; align-items: center; }
  li button { background: #e74c3c; padding: 6px 12px; }
  li button:hover { background: #c0392b; }
  #total { background: #1e3a5f; color: white; padding: 14px 18px; border-radius: 10px; }
  table { width: 100%; border-collapse: collapse; background: white;
          border-radius: 10px; overflow: hidden; box-shadow: 0 1px 4px rgba(0,0,0,.1); }
  th { background: #1e3a5f; color: white; text-align: left; padding: 10px; }
  td { padding: 10px; border-bottom: 1px solid #e3e8ee; }
  td button { padding: 6px 10px; font-size: 13px; }
  td button[value="Returned"] { background: #27ae60; }
  form p input { width: 100%; box-sizing: border-box; }
</style>
<nav>
  <a href="/calculator">Baggage Fee</a>
  <a href="/">Report Lost Baggage</a>
  <a href="/staff">Staff</a>
</nav>
"""

# ---------- FRONTEND: baggage fee calculator ----------
CALC_PAGE = NAV + """
<h2>Baggage Fee Calculator</h2>
<label>Ticket class:
  <select id="cls" onchange="render()">
    <option value="Economy">Economy (free 23 kg)</option>
    <option value="Business">Business (free 32 kg)</option>
  </select>
</label>
<br><br>
<input type="number" id="weight" placeholder="Weight (kg)" min="0" step="0.1">
<button onclick="addBag()">Add bag</button>
<ul id="list"></ul>
<h3 id="total"></h3>

<script>
  const limits = { Economy: 23, Business: 32 };  // free limit per class (kg)
  const pricePerKg = 10;                         // fee per extra kg (AZN)
  let bags = [];

  // Calculates the fee for extra kilograms
  function calcFee(weight, cls) {
    const extra = weight - limits[cls];
    return extra > 0 ? extra * pricePerKg : 0;
  }
  function addBag() {
    const w = parseFloat(document.getElementById("weight").value);
    if (isNaN(w) || w <= 0) { alert("Please enter a valid weight"); return; }
    bags.push(w);
    document.getElementById("weight").value = "";
    render();
  }
  function removeBag(i) { bags.splice(i, 1); render(); }
  function render() {
    const cls = document.getElementById("cls").value;
    let total = 0, html = "";
    bags.forEach((w, i) => {
      const fee = calcFee(w, cls);
      total += fee;
      html += "<li><span>Bag " + (i + 1) + ": " + w + " kg — " + fee.toFixed(2) +
              " AZN</span> <button onclick='removeBag(" + i + ")'>Remove</button></li>";
    });
    document.getElementById("list").innerHTML = html;
    document.getElementById("total").textContent = "Total: " + total.toFixed(2) + " AZN";
  }
  render();
</script>
"""

# ---------- BACKEND: lost baggage form ----------
FORM_PAGE = NAV + """
<h2>Lost Baggage Report</h2>
{% if ok %}<p style="color:green">Report saved successfully!</p>{% endif %}
<form method="post">
  <p>Passenger name: <input name="passenger_name" required></p>
  <p>Flight number: <input name="flight_number" required></p>
  <p>Bag description: <input name="bag_description" required></p>
  <p>Date: <input type="date" name="date" required></p>
  <button>Submit</button>
</form>
"""

# ---------- BACKEND: staff page ----------
STAFF_PAGE = NAV + """
<h2>Staff: Lost Baggage Reports</h2>
<p><b>Open reports: {{ open_count }}</b></p>
<form method="get">
  Filter by status:
  <select name="status" onchange="this.form.submit()">
    <option value="">All</option>
    {% for s in ["Open", "Found", "Returned"] %}
      <option value="{{ s }}" {% if s == current %}selected{% endif %}>{{ s }}</option>
    {% endfor %}
  </select>
</form>
<br>
<table>
  <tr>
    <th>ID</th><th>Passenger</th><th>Flight</th><th>Description</th>
    <th>Date</th><th>Status</th><th>Action</th>
  </tr>
  {% for r in reports %}
  <tr>
    <td>{{ r.id }}</td>
    <td>{{ r.passenger_name }}</td>
    <td>{{ r.flight_number }}</td>
    <td>{{ r.bag_description }}</td>
    <td>{{ r.date }}</td>
    <td>{{ r.status }}</td>
    <td>
      <form method="post" action="/status/{{ r.id }}" style="display:inline">
        <button name="status" value="Found">Found</button>
        <button name="status" value="Returned">Returned</button>
      </form>
    </td>
  </tr>
  {% endfor %}
</table>
"""

@app.route("/calculator")
def calculator():
    return CALC_PAGE

@app.route("/", methods=["GET", "POST"])
def new_report():
    if request.method == "POST":
        with db() as con:
            con.execute(
                "INSERT INTO reports (passenger_name, flight_number, bag_description, date, status) "
                "VALUES (?, ?, ?, ?, 'Open')",
                (request.form["passenger_name"], request.form["flight_number"],
                 request.form["bag_description"], request.form["date"]),
            )
        return redirect("/?ok=1")
    return render_template_string(FORM_PAGE, ok=request.args.get("ok"))

@app.route("/staff")
def staff():
    current = request.args.get("status", "")
    con = db()
    if current:
        reports = con.execute("SELECT * FROM reports WHERE status = ? ORDER BY id DESC", (current,)).fetchall()
    else:
        reports = con.execute("SELECT * FROM reports ORDER BY id DESC").fetchall()
    open_count = con.execute("SELECT COUNT(*) FROM reports WHERE status = 'Open'").fetchone()[0]
    con.close()
    return render_template_string(STAFF_PAGE, reports=reports, open_count=open_count, current=current)

@app.route("/status/<int:report_id>", methods=["POST"])
def change_status(report_id):
    status = request.form["status"]
    if status in ("Found", "Returned"):
        with db() as con:
            con.execute("UPDATE reports SET status = ? WHERE id = ?", (status, report_id))
    return redirect("/staff")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)