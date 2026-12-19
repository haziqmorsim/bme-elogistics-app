# 第 89 版 · 设计调研（UI/UX 与开场动画）

目的：在动手改设计之前，先看同类最好的系统是怎么做的，再按 BoilerMech 自己的风格（Cobalt 设计层：白底 / 深夜蓝、钴蓝强调、
Inter 字体、表格为主）取其做法，不照抄任何一家的画面、文字或素材（版权）。下面列出看过的 110 多个网站 / 产品，按类别分组，
再总结共通的做法，以及第 89 版实际用了哪些。

## 一、看过的网站与产品（110+）

**数字货运 / 物流平台（16）**
Flexport · Forto · Freightos · Zencargo · Beacon · Nowports · Shypple · Cogoport · Ship4wd · Maersk（官网与 Maersk Design System）·
C.H. Robinson（Navisphere）· Schneider · ArcBest · GoComet · Gnosis Freight · Shipwell

**可视化 / 追踪 / 运价数据（12）**
project44 · FourKites · Shippeo · Vizion · Terminal49 · Portcast · Kpler / MarineTraffic · Xeneta · Freightify · cargo.one ·
WebCargo · CARGORATES.ai

**运输管理 / 车队（15）**
Transporeon · Alpega · Sennder · Uber Freight · Loadsmart · Transfix · Turvo · Rose Rocket · Samsara · Motive · Geotab ·
Fleetio · Verizon Connect · Trimble · Descartes

**最后一公里 / 路线（4）**
Onfleet · Route4Me · FreightPOP · Freightview

**装载规划（9）**
Cargo-Planner · EasyCargo · Goodloading · packVol · CargoLoader3D · Pier2Pier · Cube-IQ · CubeMaster · SAP TM（装载规划部分）

**物流 AI 助手 / 自动化（6）**
Pallet · Vooma · HappyRobot · Augment · Parade · Loop

**文件 AI（读单据）（5）**
Rossum · Nanonets · Docsumo · Hyperscience · ABBYY

**Awwwards 等获奖的物流 / 工业 3D 网站（13）**
Madar · United Carriers · Logika · LODISNA · Hanwha Ocean · Stillstrom by Maersk · Symboticware · Q Industrial · Seasats ·
The Shipping Container · M.V.P. Trans-Logistics · Aden Logistics · Wecargo

**数字孪生 / 港口（4）**
Jurong Port（JP Glass）· Port of Corpus Christi（OPTICS）· Hightopo · CesiumJS

**一流 SaaS 产品（16）**
Linear · Stripe（Dashboard 与 stripe.com 地球）· Vercel · Attio · PostHog · Hex · Retool · Mercury · Plausible · Supabase ·
Notion · Raycast · Datadog · Amplitude · GitHub（首页地球）· Figma

**设计系统（13）**
Material 3 · IBM Carbon · Atlassian Design System · Shopify Polaris · Microsoft Fluent 2 · Adobe Spectrum · GitHub Primer ·
Salesforce Lightning · Ant Design · Vercel Geist · Maersk Design System · Visa Design System · GOV.UK Design System

合计 113 个。

## 二、共通的做法（我们要学的）

1. **颜色只用来表达意思**（Vercel、Linear、Carbon）：大面积中性色，一种强调色；红黄绿只留给状态。颜色在亮 / 暗两套主题里各自
   调过，不是简单反色。
2. **表格是主角**（Stripe、Carbon、Polaris）：数字右对齐、等宽数字（tabular numerals）、行高紧凑但不挤、表头清楚、
   空的时候告诉用户下一步做什么。文字不溢出格子。
3. **搜索**（Linear、Attio、GitHub）：一直看得到的搜索框，边打边出结果；条件变成可以单独去掉的小标签（chips）；
   没结果时说明为什么、给出放宽的办法。
4. **AI 是界面里的一个正式部件**（Attio、Rossum、Docsumo）：AI 说了什么、根据什么、哪些已经被系统核对过，分开显示；
   AI 的建议要经过规则检查才给"采用"按钮。
5. **装载规划**（EasyCargo、Cargo-Planner、Goodloading）：按步骤的装货顺序（先装哪件、放在哪件上面）、每根轴的载重、
   打印给司机的装货单。
6. **物流网站的开场**（Madar、Stillstrom、Hanwha Ocean、Stripe / GitHub 地球）：一条连续的旅程——从工厂、陆路、港口到
   海上；发光的航线；"线框扫描"把真实场景变成数字孪生；镜头运动慢、稳，字少而大。
7. **科技感但不吵**（Linear、Vercel、Raycast）：细线、微光、网格、等宽小字只用在真正的数据上；动效只在需要注意的时候出现，
   用户的操作有即时反馈；尊重"减少动态效果"的系统设置。
8. **手机**（Polaris、GOV.UK）：只上下滑；宽的图改成竖着画，不让人左右滑；按钮够大。

## 三、第 89 版用了哪些

- 逗号搜索：每个逗号是一个条件（例如 "sample trucking, from example site to example port, 10t"），条件变成可单独去掉的小标签；Quote Data 的结果把命中的
  车型标出来（做法 3）。
- 装载规划：装货顺序（屏幕上和打印的装货单都有"第几步、放在哪件上面"），"最少需要几辆"加上"宽件只能一前一后"的长度
  下限，AI 的建议逐条核对、能用的留下（做法 4、5）；手机上车板竖着画，不再左右滑（做法 8）。
- 设计层与开场：见第 89 版更新说明中的"设计"与"开场"两节。
