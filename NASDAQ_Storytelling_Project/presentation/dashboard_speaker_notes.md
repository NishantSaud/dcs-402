# Dashboard demo: speaker notes (about 4 minutes)

Start the dashboard first with `.venv/bin/python main.py dashboard`, then open http://127.0.0.1:8050.

---

**1. Opening (15 s)**
"This dashboard tells the same story as the slides, *Hindsight Is 20%*, and also lets you check it yourself. Every number comes from the same code as the slides."

**2. The filter bar (30 s)**: *point at the top bar*
"One bar controls every chart. **Focus stock** is the company we study; it starts on NVIDIA. **Compare with** adds up to four others. **Period** jumps to an era, such as the dot-com crash or the financial crisis, or you can pick your own dates."
- Each stock keeps the same colour on every chart. Orange-red is never a stock; it always means "look here".

**3. The story tab (60 s)**: *scroll slowly*
"The top shows the puzzle: $1 in today's companies became $127, but $1 in the real index became only $7.57. Then come the four reasons, one per section: the data only has survivors, a few stocks did most of the work, every winner crashed first, and in a crash everything falls together."
- *Click* **"Explore any stock's falls and recoveries →"**. "Every section links to the tab where you can test it on any stock."

**4. Performance (30 s)**
"The cards show the focus stock next to QQQ over the same days: total return, yearly growth, worst fall and how bumpy the ride was. Hover over any card for a plain-English definition."
- *Change Period to "Dot-com crash 2000–02"*: "Every card and chart updates at once."

**5. Risk (30 s)**
"Here you see how deep each fall was and how long recovery took. NVIDIA lost 89% before it became a winner."

**6. Compare & sectors (30 s)**
"Each dot is a stock: risk on one axis, growth on the other." *Click a dot*: "Clicking a stock makes it the focus on every tab."
- "We report what was *not* true as well: riskier stocks did not reliably earn more."

**7. Data & method (20 s)**
"The full table of all 98 stocks. Sort it, filter it, or click a row to focus that stock. Everything can be downloaded, and the method and limitations are written here."

**8. Trust features (15 s)**
"Every chart has a **Table view** button that shows its exact numbers, which also helps screen-reader users. The colours are colour-blind safe."

**9. Close (10 s)**
"So the slides tell the story, and the dashboard lets you question it. Thank you."

---

**If asked**
- *Why do the dashboard and slides match?* One function (`story_numbers()`) produces every headline number for both.
- *Is this a prediction?* No. It's history only: no forecasts and no investment advice.
- *Why QQQ?* It's the fund people could actually buy, so it shows what investors really earned.
