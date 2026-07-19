<callout icon="📁" color="blue_bg">
	**7709 CSOP SK Hynix Daily (2x) Leveraged Product** — reference pack<br>Official CSOP daily reports (xlsx), prospectus PDF, and parsed NAV table<br>Updated: 2026-07-18 · Source: `uv run python read_7709_nav.py` + IBKR daily closes
</callout>
<table_of_contents/>
---
## 1. Official NAV history (from CSOP xlsx)
Parsed from 33 CSOP daily trading-data workbooks. Underlying closes from IBKR (`000660` KRX). `n/a` on 660 = KRX closed that day (e.g. 2026-07-17 Korea Constitution Day → NAV frozen, extreme discount).
<table fit-page-width="true" header-row="true">
<tr>
<td>**Date**</td>
<td>**NAV/unit (HKD)**</td>
<td>**NAV ROC %**</td>
<td>**660 close (KRW)**</td>
<td>**660 ROC %**</td>
<td>**660 KRW 2x %**</td>
<td>**Prem/Disc %**</td>
<td>**Issued units**</td>
</tr>
<tr>
<td>2026-06-01</td>
<td>141.2108</td>
<td>—</td>
<td>2,363,000</td>
<td>—</td>
<td>—</td>
<td>+2.19</td>
<td>605,000,000</td>
</tr>
<tr>
<td>2026-06-02</td>
<td>139.4864</td>
<td>-1.22</td>
<td>2,360,000</td>
<td>-0.13</td>
<td>-0.25</td>
<td>-0.31</td>
<td>609,500,000</td>
</tr>
<tr>
<td>2026-06-03</td>
<td>139.4864</td>
<td>+0.00</td>
<td>n/a</td>
<td>—</td>
<td>—</td>
<td>+4.81</td>
<td>609,500,000</td>
</tr>
<tr>
<td>2026-06-04</td>
<td>131.1094</td>
<td>-6.01</td>
<td>2,298,000</td>
<td>-2.63</td>
<td>-5.25</td>
<td>+1.06</td>
<td>613,500,000</td>
</tr>
<tr>
<td>2026-06-05</td>
<td>104.4900</td>
<td>-20.30</td>
<td>2,070,000</td>
<td>-9.92</td>
<td>-19.84</td>
<td>+2.31</td>
<td>636,000,000</td>
</tr>
<tr>
<td>2026-06-08</td>
<td>87.7990</td>
<td>-15.97</td>
<td>1,911,000</td>
<td>-7.68</td>
<td>-15.36</td>
<td>+12.30</td>
<td>658,000,000</td>
</tr>
<tr>
<td>2026-06-09</td>
<td>116.1857</td>
<td>+32.33</td>
<td>2,215,000</td>
<td>+15.91</td>
<td>+31.82</td>
<td>-2.10</td>
<td>691,000,000</td>
</tr>
<tr>
<td>2026-06-10</td>
<td>97.3639</td>
<td>-16.20</td>
<td>2,048,000</td>
<td>-7.54</td>
<td>-15.08</td>
<td>+1.00</td>
<td>699,000,000</td>
</tr>
<tr>
<td>2026-06-11</td>
<td>101.5069</td>
<td>+4.26</td>
<td>2,101,000</td>
<td>+2.59</td>
<td>+5.18</td>
<td>+4.43</td>
<td>707,000,000</td>
</tr>
<tr>
<td>2026-06-12</td>
<td>106.5432</td>
<td>+4.96</td>
<td>2,150,000</td>
<td>+2.33</td>
<td>+4.66</td>
<td>+0.01</td>
<td>707,000,000</td>
</tr>
<tr>
<td>2026-06-15</td>
<td>119.2319</td>
<td>+11.91</td>
<td>2,288,000</td>
<td>+6.42</td>
<td>+12.84</td>
<td>+1.65</td>
<td>707,500,000</td>
</tr>
<tr>
<td>2026-06-16</td>
<td>129.6057</td>
<td>+8.70</td>
<td>2,382,000</td>
<td>+4.11</td>
<td>+8.22</td>
<td>-0.89</td>
<td>707,500,000</td>
</tr>
<tr>
<td>2026-06-17</td>
<td>144.0673</td>
<td>+11.16</td>
<td>2,521,000</td>
<td>+5.84</td>
<td>+11.67</td>
<td>+0.51</td>
<td>707,500,000</td>
</tr>
<tr>
<td>2026-06-18</td>
<td>161.0792</td>
<td>+11.81</td>
<td>2,685,000</td>
<td>+6.51</td>
<td>+13.01</td>
<td>-0.05</td>
<td>701,500,000</td>
</tr>
<tr>
<td>2026-06-22</td>
<td>189.0799</td>
<td>+17.38</td>
<td>2,919,000</td>
<td>+8.72</td>
<td>+17.43</td>
<td>-0.76</td>
<td>698,500,000</td>
</tr>
<tr>
<td>2026-06-23</td>
<td>139.9250</td>
<td>-26.00</td>
<td>2,555,000</td>
<td>-12.47</td>
<td>-24.94</td>
<td>+2.77</td>
<td>685,500,000</td>
</tr>
<tr>
<td>2026-06-24</td>
<td>142.8404</td>
<td>+2.08</td>
<td>2,580,000</td>
<td>+0.98</td>
<td>+1.96</td>
<td>+7.81</td>
<td>685,500,000</td>
</tr>
<tr>
<td>2026-06-25</td>
<td>181.3900</td>
<td>+26.99</td>
<td>2,917,000</td>
<td>+13.06</td>
<td>+26.12</td>
<td>+0.56</td>
<td>688,500,000</td>
</tr>
<tr>
<td>2026-06-26</td>
<td>148.7339</td>
<td>-18.00</td>
<td>2,673,000</td>
<td>-8.36</td>
<td>-16.73</td>
<td>+5.56</td>
<td>688,500,000</td>
</tr>
<tr>
<td>2026-06-29</td>
<td>143.5321</td>
<td>-3.50</td>
<td>2,628,000</td>
<td>-1.68</td>
<td>-3.37</td>
<td>+2.28</td>
<td>693,000,000</td>
</tr>
<tr>
<td>2026-06-30</td>
<td>146.1154</td>
<td>+1.80</td>
<td>2,650,000</td>
<td>+0.84</td>
<td>+1.67</td>
<td>+1.97</td>
<td>701,500,000</td>
</tr>
<tr>
<td>2026-07-02</td>
<td>93.6164</td>
<td>-35.93</td>
<td>2,187,000</td>
<td>-17.47</td>
<td>-34.94</td>
<td>+17.07</td>
<td>703,500,000</td>
</tr>
<tr>
<td>2026-07-03</td>
<td>114.3276</td>
<td>+22.12</td>
<td>2,425,000</td>
<td>+10.88</td>
<td>+21.76</td>
<td>+2.16</td>
<td>715,000,000</td>
</tr>
<tr>
<td>2026-07-06</td>
<td>103.2545</td>
<td>-9.69</td>
<td>2,343,000</td>
<td>-3.38</td>
<td>-6.76</td>
<td>+5.27</td>
<td>729,000,000</td>
</tr>
<tr>
<td>2026-07-07</td>
<td>91.8200</td>
<td>-11.07</td>
<td>2,201,000</td>
<td>-6.06</td>
<td>-12.12</td>
<td>-0.13</td>
<td>737,000,000</td>
</tr>
<tr>
<td>2026-07-08</td>
<td>81.0411</td>
<td>-11.74</td>
<td>2,076,000</td>
<td>-5.68</td>
<td>-11.36</td>
<td>+2.10</td>
<td>764,500,000</td>
</tr>
<tr>
<td>2026-07-09</td>
<td>89.2362</td>
<td>+10.11</td>
<td>2,186,000</td>
<td>+5.30</td>
<td>+10.60</td>
<td>+7.58</td>
<td>774,000,000</td>
</tr>
<tr>
<td>2026-07-10</td>
<td>88.8653</td>
<td>-0.42</td>
<td>2,180,000</td>
<td>-0.27</td>
<td>-0.55</td>
<td>+0.60</td>
<td>780,000,000</td>
</tr>
<tr>
<td>2026-07-13</td>
<td>60.7268</td>
<td>-31.66</td>
<td>1,845,000</td>
<td>-15.37</td>
<td>-30.73</td>
<td>-1.36</td>
<td>798,500,000</td>
</tr>
<tr>
<td>2026-07-14</td>
<td>64.8474</td>
<td>+6.79</td>
<td>1,913,000</td>
<td>+3.69</td>
<td>+7.37</td>
<td>+0.54</td>
<td>893,500,000</td>
</tr>
<tr>
<td>2026-07-15</td>
<td>76.3880</td>
<td>+17.80</td>
<td>2,082,000</td>
<td>+8.83</td>
<td>+17.67</td>
<td>-6.03</td>
<td>927,500,000</td>
</tr>
<tr>
<td>2026-07-16</td>
<td>58.4392</td>
<td>-23.50</td>
<td>1,842,000</td>
<td>-11.53</td>
<td>-23.05</td>
<td>-3.35</td>
<td>885,500,000</td>
</tr>
<tr color="orange_bg">
<td>2026-07-17</td>
<td>58.4392</td>
<td>+0.00</td>
<td>n/a</td>
<td>—</td>
<td>—</td>
<td>-23.34</td>
<td>885,500,000</td>
</tr>
</table>
<callout icon="⚠️" color="orange_bg">
	**2026-07-17:** Korea holiday / HK open — official NAV unchanged, 7709 still traded → xlsx premium **−23.34%** (calendar dislocation, not a same-day 660 move).
</callout>
---
## 2. Prospectus (PDF)
Product offering document — Appendix 23 covers 7709 (KRX / KRW / daily 2× reset).
<file src="file://%7B%22source%22%3A%22attachment%3Ae48f41e5-4856-40bc-b398-703ee36d0755%3A2026071500705_c.pdf%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80ec-ab26-ce5ab35990c5%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
---
## 3. CSOP daily trading-data files (xlsx)
One workbook per trading day (multi-product sheet; 7709 is one column). Filenames are CSOP document IDs.
<details>
<summary>**33 daily xlsx files (2026-06-01 → 2026-07-17)**</summary>
<file src="file://%7B%22source%22%3A%22attachment%3Ae9f8944c-f299-41d8-9e7e-e1423b2053e0%3A2026060103763_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80ce-8917-cc11bd79bfe9%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A35e6087a-eb5a-45c8-a73e-5260ef4a1827%3A2026060202715_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80ae-ac37-f3666bc639f2%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A082c205d-67ca-4727-8728-6d1f5751f4bb%3A2026060302449_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-8029-beb3-f2e7c3102c36%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Abc3345ca-aac5-4161-a002-380baf2f02fc%3A2026060402720_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-805f-871b-e6c9b29ce6ab%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A1135853e-2bd7-4231-a533-bd586a640cd0%3A2026060502275_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-8010-abe0-e678f96f038b%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A7774a174-a134-4360-8e01-ec693a1a06d1%3A2026060802209_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-8066-b3dd-d06d348f1ef1%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A53b50759-b3a1-4aa6-a08f-d6e78238a59e%3A2026060901761_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80af-b330-f414aa952cd2%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A939f33ce-2237-4629-8a73-8020530a1782%3A2026061001441_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-803a-adf6-df990a904b3d%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Adf15dc9b-ff7d-4a55-ad38-dd5199157d51%3A2026061101382_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80d3-920d-d9e942e29a35%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Ab015a95a-7618-4252-b5c2-dceadd16f477%3A2026061201607_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-809c-944d-c2b1bb03d71f%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Adacd0936-7413-4f44-88f6-121d7aeefb9b%3A2026061501485_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-8074-a1a4-f7728418d38f%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Aaf697b60-475c-4b68-8668-9c3f1e3068e1%3A2026061601453_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-8086-9546-f1a99b96942d%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A641d56b9-cafc-4c8a-a669-50e2f091df9e%3A2026061701633_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-808c-a8ea-ecb05c3e5cc0%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A8c6e7c5c-76fc-4d00-bec7-10c6544ff6a2%3A2026061802059_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80cd-9bda-ff709f994925%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A290a5a0f-0e7e-445f-949a-b8abec41349e%3A2026062201760_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80b5-9423-ea0fabf9540a%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A6c866d6a-d2fb-4e7b-91ee-d3b558f65994%3A2026062301444_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-8035-b9f8-d11991007036%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A8d0f573a-21f5-4886-9c90-0d105c5c6a0e%3A2026062401317_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-807a-92ff-d2bf5727aedb%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Ad7792d4f-6a2e-4020-a37f-0f1079ceae03%3A2026062501709_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-808c-ad37-d6d0642b5c72%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A1e1b674d-9285-4ead-8a01-12490767d289%3A2026062602490_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80e3-be2e-c75b8e9bb682%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Abfd37f08-c87b-44c1-83a1-a836b4134ab3%3A2026062902134_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-805c-b36f-edccc8fe061e%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A9efb0d7e-e5ac-4276-bc7d-de1b97bc4d77%3A2026063002464_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80bd-b6b2-ec191744786c%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A4b2538ea-9873-47e6-816f-44d5ed025aa4%3A2026070203780_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80ab-a085-e09af3b8d543%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Aaa85c3bd-24c6-4daf-8f57-d347e2d47fbf%3A2026070302358_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-8006-aae3-d87d856e27fd%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Aac52169c-3d8e-4046-9938-0282b8ff5dd8%3A2026070602058_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80a6-9098-cefe03cf5601%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A1b429ab1-c1e3-4681-bd82-687884b54d33%3A2026070702050_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80e3-a7d3-e48b24de6107%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Abb9f8dcd-41f9-44d7-9c8b-783d9f79c3f8%3A2026070801117_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80ad-aa92-ed33a37d9838%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A9caaccd1-2749-4458-97ec-753931c6e132%3A2026070901378_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-809d-9258-edce87afcf6b%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A8ee0a81b-12b7-430b-bdea-bc7afb329ef7%3A2026071001322_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-802b-95dd-e0223337ad6a%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Adce59003-868b-47ee-b2be-557528db6ff6%3A2026071300966_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80d3-bdd2-cfc19533e2e4%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A3b34e938-2dd0-4895-9d2e-909d320d635b%3A2026071401101_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-803e-a3d8-c172f5783c88%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3Aa26549d6-1998-44d8-b3f3-f27a62f89b1b%3A2026071501224_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-8065-b9e4-c90611ba152e%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A299e0785-120f-44ea-a7cf-d168e1ecba46%3A2026071601276_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-8079-b1d3-fe545c04e9d8%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
<file src="file://%7B%22source%22%3A%22attachment%3A527b8b28-75dd-48ef-974c-def8f7084104%3A2026071701432_c.xlsx%22%2C%22permissionRecord%22%3A%7B%22table%22%3A%22block%22%2C%22id%22%3A%223a1b5ff3-ac2e-80d7-a986-cc8666c95cc4%22%2C%22spaceId%22%3A%2221708cb5-46e6-4cc4-9cdc-bc6f2107b6af%22%7D%7D"></file>
</details>
