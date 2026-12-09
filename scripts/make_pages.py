"""Generate site/index.html and site/crypto.html from one template so the two pages can't drift.

    python scripts/make_pages.py

Run it after editing site/terminal.js or site/terminal.css: the pages load them with a content
hash (?v=...), so browsers fetch the new version at once instead of a cached copy.
"""
import hashlib
import os

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")


def ver(name):
    with open(os.path.join(SITE, name), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:10]

TEMPLATE = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="theme-color" content="#000000">
<link rel="icon" href="{icon}.svg" type="image/svg+xml">
<link rel="icon" href="favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="{touch}.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="terminal.css?v={css_v}">
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js" integrity="sha384-OK7vELvjHdhUFi31JYioPIcRHTROLdcDa6ZsNWgvgLaKj+9JqhU0Ad8g4wz3CXjA" crossorigin="anonymous"></script>
</head>
<body>
<header class="top">
  <nav class="pages" aria-label="Pages">
    <a href="master.html">Overview</a>
    <a href="index.html"{eq_cur}>Equities</a>
    <a href="crypto.html"{cr_cur}>Crypto</a>
    <a href="research.html">Lab</a>
    <a href="multiasset.html">Multi-Asset</a>
    <a href="ai.html">AI Desk</a>
    <a href="sim.html">Simulator</a>
    <a href="control.html">Control</a>
  </nav>
  <form class="cmd" id="cmdform" autocomplete="off" role="search">
    <label for="cmd">CMD</label>
    <div class="cmdwrap">
      <input id="cmd" placeholder="{placeholder}" spellcheck="false" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="sugg">
      <ul id="sugg" class="sugg" role="listbox" aria-label="Suggestions" hidden></ul>
    </div>
    <button class="go" type="submit">GO</button>
  </form>
  <div class="clock">
    <span id="mkt"></span>
    <span>NY <b id="ny">--:--:--</b></span>
    <span>UTC <b id="utc">--:--:--</b></span>
    <span>Data <b id="asof">loading</b></span>
    <span id="mode"></span>{feed_sel}
    <button id="livebtn" class="badge live-off" type="button">Delayed · connect live</button>
  </div>
</header>
<div class="strip" id="strip" aria-label="{strip_label}"></div>

<main>
  <section class="p" id="mon"><h2><span>Monitor <small class="k">MON</small> <small id="livecount"></small></span><span class="tabs" id="mtabs"></span></h2><div class="body" id="monb"></div></section>
  <section class="p" id="gp"><h2><span>Price chart <small class="k">GP</small></span><span class="tabs" id="range"></span></h2>
    <div class="ghead" id="ghead"></div><div class="chart" id="gpc"></div></section>
  <section class="p" id="perf"><h2><span>Performance <small class="k">BT</small></span><span class="tabs" id="ptabs"></span></h2>
    <div class="kpis" id="kpis"></div><div class="legend" id="plegend"></div><div class="chart" id="pc" style="height:260px"></div>
    <div class="body" id="pcompare"></div><p class="note" id="note"></p></section>
  <section class="p" id="book"><h2><span>{book_title} <small class="k">PORT</small></span><span class="tabs" id="btabs"></span></h2>
    <div class="acct" id="acct"></div><div class="kpis" id="bkpis" style="grid-template-columns:repeat(4,minmax(0,1fr))"></div><div class="body" id="bookb"></div></section>
  <section class="p" id="bltr"><h2><span>Order blotter <small class="k">BLTR</small> <small id="slip"></small></span><span class="tabs" id="otabs"></span></h2><div class="body" id="bltrb"></div></section>
  <section class="p" id="sig"><h2><span title="{sig_note}">Signals <small class="k">SIG</small></span><span class="tabs" id="stabs"></span></h2><div class="body" id="sigb"></div></section>
  <section class="p" id="risk"><h2><span>Risk <small class="k">RISK</small> <small id="risklabel"></small></span><span class="tabs" id="rtabs"></span></h2><div class="body" id="riskb"></div></section>
  <section class="p" id="mth"><h2><span>Monthly returns <small class="k">MTH</small></span><small>backtest</small></h2><div class="body" id="mthb"></div></section>
  <section class="p" id="pre"><h2><span>Next trade <small class="k">PREV</small></span><small id="prelabel"></small></h2><div class="body" id="preb"></div></section>
  <section class="p" id="aud"><h2><span>Alerts &amp; audit <small class="k">AUD</small></span><span class="tabs" id="atabs"></span></h2><div class="body" id="audb"></div></section>
  <section class="p" id="dh"><h2><span>Data health <small class="k">DATA</small></span><small id="dhlabel"></small></h2><div class="body" id="dhb"></div></section>
  <section class="p" id="fc"><h2><span>Forecasts <small class="k">FCST</small></span><small id="fclabel"></small></h2><div class="body" id="fcb"></div></section>
</main>

<nav class="fkeys" id="fkeys" aria-label="Functions"></nav>
<p class="foot">{foot} Nothing here is investment advice.
  <a href="https://github.com/quantercoder/alphaforge">Source</a> · <a href="https://github.com/quantercoder/alphaforge/blob/main/docs/MATH.md">Model</a> ·
  <a href="https://github.com/quantercoder/alphaforge/blob/main/docs/RESEARCH.md">Research</a> ·
  Charts by <a href="https://www.tradingview.com/lightweight-charts/">TradingView Lightweight Charts</a></p>

<dialog id="livedlg">
  <h3>Live prices</h3>
  <p>{live_text} Use the API key from an Alpaca <b>paper</b> account: it can read market data and can't touch real money.</p>
  <form method="dialog">
    <label>API key ID <input id="lk" autocomplete="off" spellcheck="false"></label>
    <label>Secret key <input id="ls" type="password" autocomplete="off"></label>
    <label><input type="checkbox" id="lremember"> Remember on this device</label>
    <p class="mut">Keys go only to stream.data.alpaca.markets. They're saved in this browser only if you tick the box.</p>
    <p class="mut" id="lerr"></p>
    <div class="row"><button class="go" value="connect">Connect</button><button value="cancel">Cancel</button><button value="disconnect">Disconnect</button></div>
  </form>
</dialog>

<dialog id="help">
  <h3>Commands</h3>
  <p>Type in the command line: suggestions appear as you type, matching tickers, company names and functions. Use the arrow keys and Enter, or Tab to complete. Any letter you press outside a field jumps to it.</p>
  <p>{help_tickers}<br>
  <code>MON</code> monitor · <code>PORT</code> book · <code>BLTR</code> orders · <code>SIG</code> signals<br>
  <code>RISK</code> risk · <code>BT</code> backtest · <code>MTH</code> monthly · <code>HELP</code> this panel<br>
  <code>ATTR</code> P&amp;L attribution · <code>FACT</code> factor risk · <code>STRESS</code> stress tests · <code>LIQ</code> liquidity · <code>LIM</code> limits<br>
  <code>EXP</code> active weights · <code>TCA</code> trading costs · <code>IC</code> signal decay · <code>PREV</code> next trade · <code>DATA</code> data health · <code>AUD</code> alerts &amp; audit · <code>FCST</code> forecasts<br>
  <code>EQUITY</code> / <code>CRYPTO</code> switch page · <code>LIVE</code> real-time prices · <code>LIVE OFF</code> disconnect{live_list}</p>
  <p>F1 to F9 map to the function bar. Data refreshes every five minutes; with LIVE on, prices and P&amp;L update tick by tick.</p>
  <form method="dialog"><button class="go">Close</button></form>
</dialog>

<script>window.PAGE = {{ kind: "{kind}", data: "{data}" }};</script>
<script src="terminal.js?v={js_v}"></script>
</body>
</html>
'''

PAGES = {
    "index.html": dict(
        title="AlphaForge Terminal", kind="equity", icon="favicon", touch="apple-touch-icon", data="data.json", eq_cur=' aria-current="page"', cr_cur="",
        desc="AlphaForge equities: multi-factor stock strategy with live paper book, signals, risk and research.",
        placeholder="Ticker or company (NVDA, apple), or a function: PORT, SIG, RISK, BT, HELP",
        strip_label="Markets", book_title="Equities book",
        sig_note="cross-sectional z-scores",
        foot="Equities sleeve. Delayed data from Yahoo Finance; live prices and account data from Alpaca.",
        live_text="Streams real-time stock trades from Alpaca's free IEX feed for up to 30 tickers, during market hours (9:30 to 16:00 New York). Every ticker you open is live tracked; past 30, the one you opened longest ago drops off.",
        help_tickers="<code>NVDA</code> or <code>nvidia</code>: chart it and live track it",
        live_list=" · <code>LIVE LIST</code> tracked tickers", feed_sel=""),
    "crypto.html": dict(
        title="AlphaForge Crypto", kind="crypto", icon="favicon-crypto", touch="apple-touch-icon-crypto", data="crypto.json", eq_cur="", cr_cur=' aria-current="page"',
        desc="AlphaForge crypto: trend-following crypto sleeve with live paper book, signals, risk and research.",
        placeholder="Coin (BTC, ether, sol), or a function: PORT, SIG, RISK, BT, HELP",
        strip_label="Coins", book_title="Crypto book",
        sig_note="time-series trend",
        foot="Crypto sleeve, kept separate from the stock strategy. Daily data from Yahoo Finance; live prices from Alpaca, or Coinbase as the backup; account data from Alpaca.",
        live_text="Crypto prices stream live 24/7. Pick the source with the Feed switch next to this chip: Coinbase needs no key and works in any number of windows; Alpaca matches your account but uses your one Alpaca connection, so it can clash with the equities page. If Alpaca fails, the page falls back to Coinbase. Enter your key here to use Alpaca, or leave it empty and press Connect for Coinbase. Every coin you open is live tracked; past 30, the one you opened longest ago drops off.",
        help_tickers="<code>BTC</code> or <code>solana</code>: chart it and live track it",
        live_list=" · <code>LIVE LIST</code> tracked coins",
        feed_sel='\n    <span class="feed">Feed <span class="tabs" id="feedsel" role="group" aria-label="Live price source">'
                 '<button type="button" data-f="coinbase">Coinbase</button><button type="button" data-f="alpaca">Alpaca</button></span></span>'),
}

LAB = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AlphaForge Lab</title>
<meta name="description" content="AlphaForge research lab: market regime, multi-model forecasts with out-of-sample records, risk, strategy comparison and portfolio construction, every number labelled as data or model.">
<meta name="theme-color" content="#000000">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="icon" href="favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="terminal.css?v={css_v}">
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js" integrity="sha384-OK7vELvjHdhUFi31JYioPIcRHTROLdcDa6ZsNWgvgLaKj+9JqhU0Ad8g4wz3CXjA" crossorigin="anonymous"></script>
</head>
<body>
<header class="top">
  <nav class="pages" aria-label="Pages">
    <a href="master.html">Overview</a>
    <a href="index.html">Equities</a>
    <a href="crypto.html">Crypto</a>
    <a href="research.html" aria-current="page">Lab</a>
    <a href="multiasset.html">Multi-Asset</a>
    <a href="ai.html">AI Desk</a>
    <a href="sim.html">Simulator</a>
    <a href="control.html">Control</a>
  </nav>
  <div class="labhead"><b>Research Lab</b> <span class="mut">regime · forecasts · risk · strategies · portfolio</span></div>
  <div class="clock">
    <span><span class="tag d">DATA</span> measured</span><span><span class="tag m">MODEL</span> estimated</span>
    <span>Built <b id="built">loading</b></span>
    <span>NY <b id="ny">--:--:--</b></span>
  </div>
</header>
<div class="strip" id="lstrip" aria-label="Key readings"></div>
<main class="lab">
  <section class="p" id="reg"><h2><span>Regime &amp; alerts <span class="tag m">MODEL</span></span><small id="regdate"></small></h2><div class="body" id="regb"></div></section>
  <section class="p" id="mac"><h2><span>Macro &amp; cross-asset <span class="tag d">DATA</span></span><small id="macdate"></small></h2><div class="body" id="macb"></div></section>
  <section class="p" id="brd"><h2><span>Breadth &amp; sectors <span class="tag d">DATA</span></span><small id="brddate"></small></h2><div class="body" id="brdb"></div></section>
  <section class="p" id="fcm"><h2><span>Market forecast: SPY, 7 models + ensemble <span class="tag m">MODEL</span></span><span class="tabs" id="htabs"></span></h2><div class="body" id="fcmb"></div><div class="chart" id="fcmc" style="height:200px"></div><p class="note" id="fcmnote"></p></section>
  <section class="p" id="fcs"><h2><span>Stock forecasts: ML ensemble, S&amp;P 500 <span class="tag m">MODEL</span></span><span class="tabs" id="stabs"></span></h2><div class="body" id="fcsb"></div></section>
  <section class="p" id="stl"><h2><span>Strategy lab, net of costs <span class="tag m">MODEL</span></span><small>click rows to chart them</small></h2>
    <div class="legend" id="stlleg"></div><div class="chart" id="stlc" style="height:280px"></div><div class="body" id="stlb"></div></section>
  <section class="p" id="rsk"><h2><span>Risk: your paper book <span class="tag m">MODEL</span></span><small id="rskdate"></small></h2><div class="body" id="rskb"></div></section>
  <section class="p" id="pfo"><h2><span>Portfolio construction <span class="tag m">MODEL</span></span><span class="tabs" id="ptabs"></span></h2><div class="body" id="pfob"></div></section>
  <section class="p" id="lev"><h2><span>Leverage &amp; position sizing <span class="tag m">MODEL</span></span></h2><div class="body" id="levb"></div></section>
  <section class="p" id="anm"><h2><span>Unusual activity, earnings, news <span class="tag d">DATA</span></span></h2><div class="body" id="anmb"></div></section>
  <section class="p" id="dq"><h2><span>Data integrity &amp; model transparency</span><small>sources, gaps, bias controls</small></h2><div class="body" id="dqb"></div></section>
</main>
<p class="foot">Research only: nothing on this page is traded, and nothing here is investment advice. Every forecast is shown with its out-of-sample record.
  <a href="https://github.com/quantercoder/alphaforge/blob/main/docs/RESEARCH_4.md">Test 4 report</a> ·
  <a href="https://github.com/quantercoder/alphaforge/blob/main/docs/MATH.md">Model</a> ·
  Charts by <a href="https://www.tradingview.com/lightweight-charts/">TradingView Lightweight Charts</a></p>
<script src="lab.js?v={lab_v}"></script>
</body>
</html>
'''

MULTI = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AlphaForge Multi-Asset</title>
<meta name="description" content="AlphaForge multi-asset: 16 ETFs across stocks, bonds, credit, real assets and currencies, seven strategies with crisis returns, and a return-target simulator.">
<meta name="theme-color" content="#000000">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="icon" href="favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="terminal.css?v={css_v}">
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js" integrity="sha384-OK7vELvjHdhUFi31JYioPIcRHTROLdcDa6ZsNWgvgLaKj+9JqhU0Ad8g4wz3CXjA" crossorigin="anonymous"></script>
</head>
<body>
<header class="top">
  <nav class="pages" aria-label="Pages">
    <a href="master.html">Overview</a>
    <a href="index.html">Equities</a>
    <a href="crypto.html">Crypto</a>
    <a href="research.html">Lab</a>
    <a href="multiasset.html" aria-current="page">Multi-Asset</a>
    <a href="ai.html">AI Desk</a>
    <a href="sim.html">Simulator</a>
    <a href="control.html">Control</a>
  </nav>
  <div class="labhead"><b>Multi-Asset</b> <span class="mut">16 ETFs · 7 strategies · crises · return targets</span></div>
  <div class="clock">
    <span><span class="tag d">DATA</span> measured</span><span><span class="tag m">MODEL</span> estimated</span>
    <span>Built <b id="built">loading</b></span>
    <span>NY <b id="ny">--:--:--</b></span>
  </div>
</header>
<div class="strip" id="lstrip" aria-label="Key readings"></div>
<main class="lab multi">
  <section class="p" id="tgt"><h2><span>Return-target simulator <span class="tag m">MODEL</span></span><small>what a target return took, historically</small></h2><div class="body" id="tgtb"></div></section>
  <section class="p" id="uni"><h2><span>Universe: 16 ETFs <span class="tag d">DATA</span></span><small id="unidate"></small></h2><div class="body" id="unib"></div></section>
  <section class="p" id="str"><h2><span>Strategies, net of costs <span class="tag m">MODEL</span></span><small>click rows to chart them</small></h2>
    <div class="legend" id="strleg"></div><div class="chart" id="strc" style="height:280px"></div><div class="body" id="strb"></div></section>
  <section class="p" id="cri"><h2><span>Crisis returns <span class="tag m">MODEL</span></span></h2><div class="body" id="crib"></div></section>
  <section class="p" id="tst"><h2><span>Pre-registered test 9 <span class="tag m">MODEL</span></span></h2><div class="body" id="tstb"></div></section>
</main>
<p class="foot">Research only: nothing on this page is traded, and nothing here is investment advice. Past returns, including leveraged ones, do not predict future returns.
  <a href="https://github.com/quantercoder/alphaforge/blob/main/docs/RESEARCH_9.md">Test 9 report</a> ·
  <a href="https://github.com/quantercoder/alphaforge/blob/main/docs/MATH.md">Model</a> ·
  Charts by <a href="https://www.tradingview.com/lightweight-charts/">TradingView Lightweight Charts</a></p>
<script src="multiasset.js?v={ma_v}"></script>
</body>
</html>
'''

AI = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AlphaForge AI Desk</title>
<meta name="description" content="AlphaForge AI crypto desk: an analyst writes the trade thesis, a fixed risk engine sizes and limits it, the Alpaca paper account executes.">
<meta name="theme-color" content="#000000">
<link rel="icon" href="favicon-crypto.svg" type="image/svg+xml">
<link rel="icon" href="favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="apple-touch-icon-crypto.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="terminal.css?v={css_v}">
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js" integrity="sha384-OK7vELvjHdhUFi31JYioPIcRHTROLdcDa6ZsNWgvgLaKj+9JqhU0Ad8g4wz3CXjA" crossorigin="anonymous"></script>
</head>
<body>
<header class="top">
  <nav class="pages" aria-label="Pages">
    <a href="master.html">Overview</a>
    <a href="index.html">Equities</a>
    <a href="crypto.html">Crypto</a>
    <a href="research.html">Lab</a>
    <a href="multiasset.html">Multi-Asset</a>
    <a href="ai.html" aria-current="page">AI Desk</a>
    <a href="sim.html">Simulator</a>
    <a href="control.html">Control</a>
  </nav>
  <div class="labhead"><b>AI Desk</b> <span class="tabs" id="desks"><a class="btn" href="ai.html" id="d-ai">Crypto</a> <a class="btn" href="ai.html?desk=stocks" id="d-ai_stocks">Stocks</a></span> <span class="mut">analyst thesis → risk engine → Alpaca paper</span></div>
  <div class="clock">
    <span><span class="tag d">PAPER</span> no real money</span>
    <span>Updated <b id="built">loading</b></span>
    <span>NY <b id="ny">--:--:--</b></span>
  </div>
</header>
<div class="strip" id="lstrip" aria-label="Key readings"></div>
<main class="lab ai">
  <section class="p" id="aiacc"><h2><span>Your Alpaca paper account <span class="tag d">DATA</span></span><small id="accsub"></small></h2><div class="body" id="accb"></div></section>
  <section class="p" id="aipen"><h2><span>Waiting for your approval</span><small>high-risk buys</small></h2><div class="body" id="penb"></div></section>
  <section class="p" id="aipos"><h2><span>Open positions <span class="tag d">DATA</span></span><small>stops and targets checked hourly</small></h2><div class="body" id="posb"></div></section>
  <section class="p" id="ainav"><h2><span id="navtitle">AI pot vs benchmark <span class="tag d">DATA</span></span><small>both start at the budget</small></h2><div class="chart" id="navc" style="height:260px"></div></section>
  <section class="p" id="aibt"><h2><span>Backtest: these rules on history <span class="tag m">MODEL</span></span><small id="btsub">the live desk code, replayed day by day</small></h2><div class="body" id="btb"></div><div class="chart" id="btc" style="height:220px"></div></section>
  <section class="p" id="aiths"><h2><span>Analyst's latest theses <span class="tag m">MODEL</span></span><small id="thsub"></small></h2><div class="body" id="thb"></div></section>
  <section class="p" id="airul"><h2><span>Your controls</span><small id="rulsub"></small></h2><div class="body" id="rulb"></div></section>
  <section class="p" id="ailog"><h2><span>Decision log</span><small>every buy, sell, approval and rejection</small></h2><div class="body" id="logb"></div></section>
</main>
<p class="foot">Paper trading only. The analyst's theses are not a demonstrated edge (see pre-registered test 10), and nothing here is investment advice.
  <a href="https://github.com/quantercoder/alphaforge/blob/main/docs/PREREGISTRATION_10.md">Test 10</a> ·
  <a href="https://github.com/quantercoder/alphaforge/blob/main/docs/LIVE_TRADING.md#ai-crypto-desk">How it works</a> ·
  Charts by <a href="https://www.tradingview.com/lightweight-charts/">TradingView Lightweight Charts</a></p>
<script src="ai.js?v={ai_v}"></script>
</body>
</html>
'''

MASTER = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AlphaForge Overview</title>
<meta name="description" content="AlphaForge overview: the whole Alpaca paper portfolio, who trades what, the biggest movers and the latest changes.">
<meta name="theme-color" content="#000000">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="icon" href="favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="terminal.css?v={css_v}">
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js" integrity="sha384-OK7vELvjHdhUFi31JYioPIcRHTROLdcDa6ZsNWgvgLaKj+9JqhU0Ad8g4wz3CXjA" crossorigin="anonymous"></script>
</head>
<body>
<header class="top">
  <nav class="pages" aria-label="Pages">
    <a href="master.html" aria-current="page">Overview</a>
    <a href="index.html">Equities</a>
    <a href="crypto.html">Crypto</a>
    <a href="research.html">Lab</a>
    <a href="multiasset.html">Multi-Asset</a>
    <a href="ai.html">AI Desk</a>
    <a href="sim.html">Simulator</a>
    <a href="control.html">Control</a>
  </nav>
  <div class="labhead"><b>Overview</b> <span class="mut">the whole portfolio at a glance</span></div>
  <div class="clock"><span><span class="tag d">PAPER</span> no real money</span><span>Updated <b id="built">loading</b></span><span>NY <b id="ny">--:--:--</b></span></div>
</header>
<div class="strip" id="lstrip" aria-label="Key readings"></div>
<main class="lab master">
  <section class="p" id="mparts"><h2><span>Who holds the money</span><small>adds up to the Alpaca account</small></h2><div class="body" id="partsb"></div></section>
  <section class="p" id="mcurve"><h2><span>Account value <span class="tag d">DATA</span></span><small>Alpaca, daily</small></h2><div class="chart" id="curvec" style="height:230px"></div></section>
  <section class="p" id="mmove"><h2><span>Your biggest movers today</span><small>holdings by % change</small></h2><div class="body" id="moveb"></div></section>
  <section class="p" id="mchg"><h2><span>Latest changes</span><small>orders at Alpaca, and which part placed them</small></h2><div class="body" id="chgb"></div></section>
  <section class="p" id="mhold"><h2><span>Everything you hold</span><small>with the part that bought it</small></h2><div class="body" id="holdb"></div></section>
  <section class="p" id="mmkt"><h2><span>Market movers</span><small>the terminals' watch lists, last close</small></h2><div class="body" id="mktb"></div></section>
</main>
<p class="foot">Paper trading only; nothing here is investment advice. Holdings and orders come straight from Alpaca (refreshed hourly by the AI desk run); market movers from the Equities and Crypto terminals.</p>
<script src="master.js?v={m_v}"></script>
</body>
</html>
'''

SIM = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AlphaForge Simulator</title>
<meta name="description" content="AlphaForge simulator: bend prices, tune every model, see how each reacts, then use the tuned settings as the main model or track them beside it.">
<meta name="theme-color" content="#000000">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="icon" href="favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="terminal.css?v={css_v}">
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js" integrity="sha384-OK7vELvjHdhUFi31JYioPIcRHTROLdcDa6ZsNWgvgLaKj+9JqhU0Ad8g4wz3CXjA" crossorigin="anonymous"></script>
</head>
<body>
<header class="top">
  <nav class="pages" aria-label="Pages">
    <a href="master.html">Overview</a>
    <a href="index.html">Equities</a>
    <a href="crypto.html">Crypto</a>
    <a href="research.html">Lab</a>
    <a href="multiasset.html">Multi-Asset</a>
    <a href="ai.html">AI Desk</a>
    <a href="sim.html" aria-current="page">Simulator</a>
    <a href="control.html">Control</a>
  </nav>
  <div class="labhead"><b>Simulator</b> <span class="mut">bend prices · tune the models · see how they react</span></div>
  <div class="clock"><span><span class="tag m">SIMULATION</span> no orders</span><span>Data <b id="built">loading</b></span><span>NY <b id="ny">--:--:--</b></span></div>
</header>
<main class="lab sim">
  <section class="p" id="scn"><h2><span>Scenario: bend the prices</span><small>after today's close</small></h2><div class="body" id="scnb"></div></section>
  <section class="p" id="shd"><h2><span>Shadow models</span><small>tracked beside the main ones, no trading</small></h2><div class="body" id="shdb"></div></section>
  <section class="p" id="lrn"><h2><span>Learner: which settings work lately</span><small>rescored after every close</small></h2><div class="body" id="lrnb"></div></section>
  <div id="models"></div>
</main>
<p class="foot">A simulation, not a forecast: it shows how the rules react to prices you choose, using daily closes (live stops are checked hourly; no slippage beyond the fixed costs; the AI desks assume every flagged buy is approved).
  The SPY volatility uses the live GARCH model; the crypto trend and AI desks are ports of the Python code. Good results on one invented path, or on past prices, are not evidence of an edge. Nothing here is investment advice.</p>
<script src="sim.js?v={s_v}"></script>
</body>
</html>
'''

CONTROL = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AlphaForge Control</title>
<meta name="description" content="AlphaForge control room: risk settings per part, approvals, runs and the kill switch.">
<meta name="theme-color" content="#000000">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self'; connect-src 'self' https://api.github.com https://raw.githubusercontent.com; base-uri 'none'; form-action 'none'">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="icon" href="favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="terminal.css?v={css_v}">
</head>
<body>
<header class="top">
  <nav class="pages" aria-label="Pages">
    <a href="master.html">Overview</a>
    <a href="index.html">Equities</a>
    <a href="crypto.html">Crypto</a>
    <a href="research.html">Lab</a>
    <a href="multiasset.html">Multi-Asset</a>
    <a href="ai.html">AI Desk</a>
    <a href="sim.html">Simulator</a>
    <a href="control.html" aria-current="page">Control</a>
  </nav>
  <div class="labhead"><b>Control</b> <span class="mut">settings · approvals · runs · kill switch</span></div>
  <div class="clock"><span><span class="tag d">PAPER</span> no real money</span><span>NY <b id="ny">--:--:--</b></span></div>
</header>
<div id="toast" class="toast hide" role="status" aria-live="polite"></div>
<main class="lab control">
  <section class="p" id="csim" hidden><h2><span>From the Simulator</span><small>settings you tuned there</small></h2><div class="body" id="simb"></div></section>
  <section class="p" id="cauth"><h2><span>Connection</span><small>your GitHub token, kept in this browser</small></h2><div class="body" id="authb"></div></section>
  <section class="p" id="capr"><h2><span>Waiting for your approval</span><small>high-risk buys and held rebalances</small></h2><div class="body" id="aprb"></div></section>
  <section class="p" id="cset"><h2><span>Risk settings</span><small>live.json, checked against safe ranges on every run</small></h2>
    <div class="form" id="settabs"></div><div class="body" id="setb"></div></section>
  <section class="p" id="cman"><h2><span>Manual order</span><small>buy or sell by hand, apart from the strategies</small></h2><div class="body" id="manb"></div></section>
  <section class="p" id="crun"><h2><span>Run now</span><small>GitHub Actions</small></h2><div class="body" id="runb"></div></section>
  <section class="p" id="ckil"><h2><span>Kill switch</span><small>stop a part, sell its holdings</small></h2><div class="body" id="killb"></div></section>
  <section class="p" id="calr"><h2><span>Alerts and notifications</span></h2><div class="body" id="alrb"></div></section>
</main>
<p class="foot">Paper account. The page never changes the broker or turns on real money; those stay in the code and repository settings.
  <a href="https://github.com/quantercoder/alphaforge/blob/main/docs/LIVE_TRADING.md#control-page">How it works</a></p>
<script src="control.js?v={ctl_v}"></script>
</body>
</html>
'''

for fname, v in PAGES.items():
    with open(os.path.join(SITE, fname), "w", encoding="utf-8", newline="\n") as f:
        f.write(TEMPLATE.format(**v, css_v=ver("terminal.css"), js_v=ver("terminal.js")))
if os.path.exists(os.path.join(SITE, "multiasset.js")):
    with open(os.path.join(SITE, "multiasset.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(MULTI.format(css_v=ver("terminal.css"), ma_v=ver("multiasset.js")))
if os.path.exists(os.path.join(SITE, "lab.js")):
    with open(os.path.join(SITE, "research.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(LAB.format(css_v=ver("terminal.css"), lab_v=ver("lab.js")))
if os.path.exists(os.path.join(SITE, "ai.js")):
    with open(os.path.join(SITE, "ai.html"), "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(AI.format(css_v=ver("terminal.css"), ai_v=ver("ai.js")))
if os.path.exists(os.path.join(SITE, "master.js")):
    with open(os.path.join(SITE, "master.html"), "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(MASTER.format(css_v=ver("terminal.css"), m_v=ver("master.js")))
if os.path.exists(os.path.join(SITE, "sim.js")):
    with open(os.path.join(SITE, "sim.html"), "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(SIM.format(css_v=ver("terminal.css"), s_v=ver("sim.js")))
if os.path.exists(os.path.join(SITE, "control.js")):
    import json, sys
    sys.path.insert(0, os.path.dirname(SITE))
    from alphaforge.controls import schema
    from alphaforge.live import load_config
    from alphaforge.ai_agent import AI_DEFAULTS, AI_STOCK_DEFAULTS
    base = {**load_config(None), "ai": AI_DEFAULTS, "ai_stocks": AI_STOCK_DEFAULTS}
    rows = []
    for f in schema():
        v = base
        for k in f["path"].split("."):
            v = v.get(k) if isinstance(v, dict) else None
        rows.append({**f, "default": v})
    with open(os.path.join(SITE, "controls.json"), "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(rows, f, indent=1)
    with open(os.path.join(SITE, "control.html"), "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(CONTROL.format(css_v=ver("terminal.css"), ctl_v=ver("control.js")))
print("pages written")
