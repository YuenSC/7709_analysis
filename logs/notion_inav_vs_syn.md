<callout icon="📊" color="blue_bg">
	**7709** — CSOP iNAV vs Synthetic NAV (KRW 2×)<br>Run: `doppler run -- uv run python compare_inav_synthetic.py --cache-only --period 21d`<br>Updated: 2026-07-19 · iNAV: Timescale `etf_inav_snapshots` (`HK.7709`) · Syn: prior official NAV + IBKR 660 KRW 2×
</callout>
<table_of_contents/>
---
## 1. Verdict
<callout icon="✅" color="green_bg">
	**For live premium / fair-value signals, prefer Synthetic NAV over CSOP iNAV.**<br>Against official EOD NAV (xlsx), Syn MAE ≈ **0.72%** vs iNAV MAE ≈ **1.64%**. Syn closer on **10 / 14** days.
</callout>
Minute-level Syn and iNAV still move together (corr ≈ **0.999**), but Syn sits ~**+1%** above iNAV on average and tracks the published official NAV better at the close.
---
## 2. Method
### Synthetic NAV
$$
\mathrm{SynNAV}_t = \mathrm{NAV}_{t-1} \times \left(1 + 2 \times \frac{P^{660,\mathrm{KRW}}_t - P^{660,\mathrm{KRW}}_{t-1}}{P^{660,\mathrm{KRW}}_{t-1}}\right)
$$
### Comparison setup
<table fit-page-width="true" header-row="true">
<tr>
<td>Item</td>
<td>Detail</td>
</tr>
<tr>
<td>Product</td>
<td>7709 CSOP SK Hynix Daily (2x)</td>
</tr>
<tr>
<td>iNAV source</td>
<td>Timescale `etf_inav_snapshots`, symbol `HK.7709`, source `ice_csop_inav`</td>
</tr>
<tr>
<td>Syn / 660</td>
<td>IBKR 1m cache (`--cache-only --period 21d`) + 660 closes from `logs/7709_nav_table.csv`</td>
</tr>
<tr>
<td>Official NAV</td>
<td>CSOP daily xlsx</td>
</tr>
<tr>
<td>Minute sample</td>
<td>**4,748** open-session 1m bars · 2026-06-29 → 2026-07-17</td>
</tr>
<tr>
<td>EOD sample</td>
<td>**14** days with overlapping Syn + iNAV + official NAV</td>
</tr>
<tr>
<td>EOD snapshot</td>
<td>Last open-session minute that day for Syn / iNAV</td>
</tr>
</table>
---
## 3. Minute: Syn vs iNAV
<table fit-page-width="true" header-row="true">
<tr>
<td>Metric</td>
<td>Value</td>
</tr>
<tr>
<td>MAE \|Syn−iNAV\|/iNAV</td>
<td>**1.323%**</td>
</tr>
<tr>
<td>Median abs</td>
<td>1.144%</td>
</tr>
<tr>
<td>Mean bias (Syn−iNAV)/iNAV</td>
<td>**+1.040%** (Syn slightly high)</td>
</tr>
<tr>
<td>Corr(Syn, iNAV)</td>
<td>**0.999382**</td>
</tr>
<tr>
<td>\|diff\| &lt; 0.5%</td>
<td>15.9% of minutes</td>
</tr>
<tr>
<td>\|diff\| &lt; 1.0%</td>
<td>43.7%</td>
</tr>
<tr>
<td>\|diff\| &lt; 2.0%</td>
<td>84.6%</td>
</tr>
<tr>
<td>Max \|diff\|</td>
<td>**12.68%** at 2026-07-02 14:27 HKT (crash-day close / snap noise)</td>
</tr>
</table>
### Minute MAE by HKT day
<table fit-page-width="true" header-row="true">
<tr>
<td>Date</td>
<td>MAE %</td>
<td>Note</td>
</tr>
<tr>
<td>2026-06-29</td>
<td>0.383</td>
<td></td>
</tr>
<tr>
<td>2026-06-30</td>
<td>0.773</td>
<td></td>
</tr>
<tr>
<td>2026-07-02</td>
<td>1.180</td>
<td>Crash day; max single-minute gap</td>
</tr>
<tr>
<td>2026-07-03</td>
<td>0.588</td>
<td></td>
</tr>
<tr>
<td>2026-07-06</td>
<td>1.444</td>
<td></td>
</tr>
<tr>
<td>2026-07-07</td>
<td>1.066</td>
<td></td>
</tr>
<tr>
<td>2026-07-08</td>
<td>1.945</td>
<td></td>
</tr>
<tr>
<td>2026-07-09</td>
<td>1.271</td>
<td></td>
</tr>
<tr>
<td>2026-07-10</td>
<td>0.722</td>
<td></td>
</tr>
<tr color="orange_bg">
<td>**2026-07-13**</td>
<td>**2.879**</td>
<td>Worst day (MAE ≥ 2%)</td>
</tr>
<tr>
<td>2026-07-14</td>
<td>1.437</td>
<td></td>
</tr>
<tr>
<td>2026-07-15</td>
<td>1.530</td>
<td></td>
</tr>
<tr>
<td>2026-07-16</td>
<td>1.910</td>
<td></td>
</tr>
<tr>
<td>2026-07-17</td>
<td>1.384</td>
<td>Korea holiday / HK open — iNAV nearly flat</td>
</tr>
</table>
---
## 4. EOD vs official NAV (primary decision table)
Error = (estimate − official) / official × 100. Lower \|error\| is better.
<table fit-page-width="true" header-row="true">
<tr>
<td>Metric</td>
<td>Synthetic</td>
<td>CSOP iNAV</td>
</tr>
<tr>
<td>**MAE vs official**</td>
<td>**0.722%**</td>
<td>1.641%</td>
</tr>
<tr>
<td>Median \|error\|</td>
<td>**0.436%**</td>
<td>1.395%</td>
</tr>
<tr>
<td>Closer days</td>
<td>**10**</td>
<td>4</td>
</tr>
<tr>
<td>Ties</td>
<td colspan="2">0</td>
</tr>
</table>
### Day-by-day EOD
<table fit-page-width="true" header-row="true">
<tr>
<td>Date</td>
<td>Official</td>
<td>Syn EOD</td>
<td>iNAV EOD</td>
<td>Syn err%</td>
<td>iNAV err%</td>
<td>Closer</td>
</tr>
<tr>
<td>2026-06-29</td>
<td>143.5321</td>
<td>143.7260</td>
<td>142.8909</td>
<td>+0.14</td>
<td>−0.45</td>
<td>syn</td>
</tr>
<tr>
<td>2026-06-30</td>
<td>146.1154</td>
<td>145.9352</td>
<td>147.6242</td>
<td>−0.12</td>
<td>+1.03</td>
<td>syn</td>
</tr>
<tr color="yellow_bg">
<td>2026-07-02</td>
<td>93.6164</td>
<td>95.0577</td>
<td>92.6912</td>
<td>+1.54</td>
<td>−0.99</td>
<td>**inav**</td>
</tr>
<tr>
<td>2026-07-03</td>
<td>114.3276</td>
<td>113.9920</td>
<td>112.6842</td>
<td>−0.29</td>
<td>−1.44</td>
<td>syn</td>
</tr>
<tr color="yellow_bg">
<td>2026-07-06</td>
<td>103.2545</td>
<td>106.5958</td>
<td>104.7217</td>
<td>+3.24</td>
<td>+1.42</td>
<td>**inav**</td>
</tr>
<tr color="yellow_bg">
<td>2026-07-07</td>
<td>91.8200</td>
<td>90.7388</td>
<td>92.5380</td>
<td>−1.18</td>
<td>+0.78</td>
<td>**inav**</td>
</tr>
<tr>
<td>2026-07-08</td>
<td>81.0411</td>
<td>81.3906</td>
<td>78.2625</td>
<td>+0.43</td>
<td>−3.43</td>
<td>syn</td>
</tr>
<tr>
<td>2026-07-09</td>
<td>89.2362</td>
<td>89.6293</td>
<td>91.1708</td>
<td>+0.44</td>
<td>+2.17</td>
<td>syn</td>
</tr>
<tr>
<td>2026-07-10</td>
<td>88.8653</td>
<td>88.7463</td>
<td>88.1886</td>
<td>−0.13</td>
<td>−0.76</td>
<td>syn</td>
</tr>
<tr>
<td>2026-07-13</td>
<td>60.7268</td>
<td>61.5535</td>
<td>58.2566</td>
<td>+1.36</td>
<td>−4.07</td>
<td>syn</td>
</tr>
<tr color="yellow_bg">
<td>2026-07-14</td>
<td>64.8474</td>
<td>65.2031</td>
<td>65.1441</td>
<td>+0.55</td>
<td>+0.46</td>
<td>**inav**</td>
</tr>
<tr>
<td>2026-07-15</td>
<td>76.3880</td>
<td>76.3050</td>
<td>74.0198</td>
<td>−0.11</td>
<td>−3.10</td>
<td>syn</td>
</tr>
<tr>
<td>2026-07-16</td>
<td>58.4392</td>
<td>58.7769</td>
<td>57.6388</td>
<td>+0.58</td>
<td>−1.37</td>
<td>syn</td>
</tr>
<tr>
<td>2026-07-17</td>
<td>58.4392</td>
<td>58.4392</td>
<td>57.5519</td>
<td>+0.00</td>
<td>−1.52</td>
<td>syn</td>
</tr>
</table>
<callout icon="⚠️" color="orange_bg">
	**When iNAV wins:** high-vol days (7/2 crash, 7/6 Syn outlier +3.24%, 7/7 mean-reversion). On calm days Syn usually wins. Do not retune leverage away from 2× just because of these gaps.
</callout>
---
## 5. Practical takeaway
1. Use **Synthetic NAV** as the primary live fair-value anchor for 7709 premium.
2. Keep **CSOP iNAV** as a cross-check; expect ~1% minute gap vs Syn.
3. Trading bands should be wider than Syn↔official noise (~**1%**) plus holiday / post-crash buffers.
4. On Korea holiday / HK open (e.g. 7/17), official NAV can freeze while 7709 still trades — treat extreme discounts as calendar dislocation.
---
## 6. Repo outputs
```bash
doppler run -- uv run python compare_inav_synthetic.py --cache-only --period 21d
open logs/7709_inav_vs_synthetic.csv
open logs/7709_inav_vs_official_daily.csv
open logs/7709_inav_vs_synthetic.html
```
| File | Content |
|------|---------|
| `logs/7709_inav_vs_synthetic.csv` | Minute Syn / iNAV / premiums |
| `logs/7709_inav_vs_official_daily.csv` | EOD vs official table |
| `logs/7709_inav_vs_synthetic.html` | Charts (incl. official diamonds + daily \|error\| bars) |
