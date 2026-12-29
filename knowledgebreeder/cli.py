"""kb: the KnowledgeBreeder command line.

    kb read     drawing.pdf --page 3            pipe skeleton from a vector page (JSON)
    kb stats    work/plant/kg                   measure the plant and the graph
    kb describe work/plant/kg                   plant description, source to sink
    kb brief    work/plant/kg P-101             everything about one item
    kb whatif   work/plant/kg fail P-101        what loses supply if it stops
    kb whatif   work/plant/kg isolate P-101     valves to close around it
    kb whatif   work/plant/kg spof              single points of failure, ranked
    kb research work/plant/kg                   questions worth checking
    kb walk     work/plant/kg --out work/plant.html   the plant as one page, what-if on click, opens offline
    kb score    work/plant/kg gold.json         score against a checked gold file

    kb log runs                                 recent runs, with cost and scores
    kb log show RUN                             one run, step by step
    kb log workers --score flow_f1              leaderboard of readers and models
    kb log compare RUN_A RUN_B                  what got better or worse, and where
    kb log start / step / end                   record work done outside kb (a model call, a person)

    kb picture add cards.md                     merge project cards into your picture
    kb picture show                             how many cards, in which areas
    kb picture overlaps / gaps / reuse          the same idea twice, what is missing, what could travel
    kb picture brief                            a short list of moves worth a look
    kb picture check                            is your picture ready for a model? five questions, and your ticks
    kb picture engines                          where your work waits: what frees the most, how long things wait
    kb picture changes                          what changed on your cards, and what left them; nothing is overwritten
    kb picture ideas                            your ideas: every idea, lesson, check and book line kb has read, with its source
    kb picture town --out work/town.html        the picture as a town, one file, opens offline
    kb picture advise                           advice written by a model, held to your own cards and your lessons
    kb picture lesson "Quiet is not dead."      teach every later run one rule, in your own words
    kb picture private "Dar Bakery"             a name that never goes to a model off this machine
    kb picture rate RUN 1 6                     mark the pieces you would act on; the share is kb's score
    kb picture page                             your newest advice run as one page: every model in one list, tick boxes
    kb picture trail                            who did what in that run, step by step, as a Vn-trail

    kb models init / list / check               which models kb may ask, and where each one lives
    kb agents                                   your agents' register, and what in it needs a person's look
    kb books add "Algorithms to Live By"        put a book on the shelf for the frame-outer
    kb books frame --model kimi --allow kimi    frame the waiting books: framework, a platform, features, a song
    kb models pick RUN NAME                     record which model's answer you chose
    kb models add gemini                        add a provider kb knows (openai, gemini, kimi, deepseek, claude)
    kb keys add gemini                          keep its key where the page can use it; nothing shows as you paste
    kb keys                                     which paid models the page asks, and what they cost today
    kb keys cap 2                               the page may spend up to $2 a day on paid models ($1 until you say)
    kb keys add github                          let Send to Claude on the page open build issues on GitHub
    kb serve                                    your inbox and advice runs as pages on this machine, for your phone
    kb inbox                                    what you sent: posts, links, screenshots, PDFs, Word files, voice notes
    kb inbox add FILES --note "why I kept it"   put files from this laptop in the inbox too
    kb inbox show ID                            one item, with the text kb read from it
    kb serve --install                          kb serve starts by itself at every login, no terminal needed
    kb where --find "reverse"                   where you were: AI chats, searches, pages and files with that word
    kb scout read work/sources                  read saved pages against your projects, look for chances
    kb scout log                                everything the scout read, with what it passed over and why

    kb process show notes/                      each person's job in plain words, joined: hand-offs, joins, decisions, checks
    kb process graph notes/ --out work/process/graph.json   the same process as a graph kb walk, stats and whatif read
    kb process whatif notes/ --stop Karim       what stops when one person stops, by all of / any of / one of
    kb process draw plant                       hear new voice notes, shape them, draw the plant map (English | عربي)

    kb thoughts                                 the map of thoughts: your cards, books and inbox, joined
    kb thoughts read                            a model reads your inbox items into thoughts, held to their lines
    kb thoughts ask "what helps the class?"     an answer from your thoughts, each sentence with its sources, and the gaps
    kb thoughts gaps                            what the map is missing: items waiting, needs nothing helps, contradictions
    kb thoughts marry --model local             a model proposes new thoughts from two of yours; you approve each
    kb thoughts approve m1a2b3c4                your yes: the new thought joins the map
    kb thoughts city --out work/thoughts/city.html   the map as a city, one file, opens offline

The graph argument is a graph.json, or the folder holding one.
The run log is one SQLite file: --db PATH, or the KB_RUNLOG variable, or runs.db here.
The picture is one private JSON file: --file PATH, or the KB_PICTURE variable, or work/picture.json here.
The models file is private too: --models-file PATH, or the KB_MODELS variable, or work/models.json here.
Your lessons are one private Markdown file: --lessons PATH, or the KB_LESSONS variable, or work/lessons.md here.
Your private list is one too: --private PATH, or the KB_PRIVATE variable, or work/private.md here.
Your inbox is one private folder: --inbox PATH, or the KB_INBOX variable, or work/inbox here.
Your keys are kept in ~/.config/kb/keys.env (or the KB_KEYS variable), which only you can read.
A model on this machine is asked freely and sees everything. Any other needs --allow NAME, for that one run, and
never gets a line that holds a phone, an email, a key, an amount of money, a name on your private list, or #private.
The page's Ask for advice allows the paid models you keep keys for, under your daily cap.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import time


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kb", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("read"); r.add_argument("pdf"); r.add_argument("--page", type=int, default=1)
    r.add_argument("--reader", default="vector_geometry"); r.add_argument("--rotation", type=int, default=0)
    r.add_argument("--out")
    r.add_argument("--runlog", help="record this read in a run log (SQLite file)")
    r.add_argument("--run", help="add the step to this run instead of starting a new one")
    for name in ("stats", "describe", "research"):
        s = sub.add_parser(name); s.add_argument("graph"); s.add_argument("--json", action="store_true")
    b = sub.add_parser("brief"); b.add_argument("graph"); b.add_argument("tag")
    w = sub.add_parser("whatif"); w.add_argument("graph"); w.add_argument("action", choices=["fail", "isolate", "spof"])
    w.add_argument("tag", nargs="?")
    wk = sub.add_parser("walk"); wk.add_argument("graph"); wk.add_argument("--out", default="work/plant.html")
    wk.add_argument("--title"); wk.add_argument("--lang", choices=["en", "ar"], default="en")
    sc = sub.add_parser("score"); sc.add_argument("graph"); sc.add_argument("gold")
    sc.add_argument("--log", help="append the headline numbers to this ledger (JSON lines)")
    sc.add_argument("--label", default="run"); sc.add_argument("--note", default="")
    sc.add_argument("--runlog", help="record the scores in a run log (SQLite file)")
    sc.add_argument("--run", help="add the step to this run instead of starting a new one")
    sc.add_argument("--worker", help="what produced the graph, e.g. the reader or pipeline name")
    sc.add_argument("--version"); sc.add_argument("--subject", help="what was scored, e.g. the sheet")
    lg = sub.add_parser("log", help="the run log")
    lg.add_argument("--db", default=os.environ.get("KB_RUNLOG", "runs.db"))
    ls = lg.add_subparsers(dest="log_cmd", required=True)
    x = ls.add_parser("runs"); x.add_argument("--task"); x.add_argument("--limit", type=int, default=20)
    x = ls.add_parser("show"); x.add_argument("run"); x.add_argument("--payloads", action="store_true")
    x = ls.add_parser("workers"); x.add_argument("--task"); x.add_argument("--score")
    x = ls.add_parser("compare"); x.add_argument("base"); x.add_argument("challenger")
    ls.add_parser("failures")
    x = ls.add_parser("export"); x.add_argument("run", nargs="?"); x.add_argument("--out")
    x = ls.add_parser("start"); x.add_argument("--task", required=True); x.add_argument("--label"); x.add_argument("--subject")
    x = ls.add_parser("end"); x.add_argument("run"); x.add_argument("--status", default="ok"); x.add_argument("--error")
    x.add_argument("--score", action="append", default=[], metavar="NAME=VALUE")
    x = ls.add_parser("step"); x.add_argument("run"); x.add_argument("--name", required=True)
    x.add_argument("--worker"); x.add_argument("--version"); x.add_argument("--subject")
    x.add_argument("--ms", type=float); x.add_argument("--tokens-in", type=int); x.add_argument("--tokens-out", type=int)
    x.add_argument("--cost", type=float); x.add_argument("--status", default="ok"); x.add_argument("--error")
    x.add_argument("--input-file"); x.add_argument("--output-file")
    x.add_argument("--score", action="append", default=[], metavar="NAME=VALUE")
    pc = sub.add_parser("picture", help="the whole picture: one person's projects as one graph")
    pc.add_argument("--file", default=os.environ.get("KB_PICTURE", "work/picture.json"),
                    help="the picture (a picture.json, or a cards file to read on the spot)")
    ps = pc.add_subparsers(dest="pic_cmd", required=True)
    x = ps.add_parser("add"); x.add_argument("cards", nargs="*", help="files holding PROJECT CARDs")
    x.add_argument("--area", action="append", default=[], help="name an area that has no card yet")
    x.add_argument("--today", help="the day kb learned these cards (YYYY-MM-DD), default today")
    ps.add_parser("show")
    x = ps.add_parser("changes", help="what changed on your cards, and what left them")
    x.add_argument("project", nargs="?", help="one project's versions, by name")
    x.add_argument("--json", action="store_true")
    for name in ("overlaps", "gaps", "reuse", "brief"):
        x = ps.add_parser(name); x.add_argument("--json", action="store_true")
        if name in ("gaps", "brief"):
            x.add_argument("--today", help="the date to count from (YYYY-MM-DD), default today")
        if name == "gaps":
            x.add_argument("--quiet-days", type=int, default=90)
    x = ps.add_parser("town"); x.add_argument("--out", default="work/town.html"); x.add_argument("--title")
    x.add_argument("--lang", choices=["en", "ar"], default="en"); x.add_argument("--today")
    x.add_argument("--quiet-days", type=int, default=90)
    mfile = os.environ.get("KB_MODELS", "work/models.json")
    runlog = os.environ.get("KB_RUNLOG", "runs.db")
    pfile = os.environ.get("KB_PRIVATE", "work/private.md")

    def asking(x):
        x.add_argument("--models-file", default=mfile, help="the models file")
        x.add_argument("--allow", action="append", default=[], metavar="NAME",
                       help="let this run send to a model that is not on this machine")
        x.add_argument("--today", help="the date to count from (YYYY-MM-DD), default today")
        x.add_argument("--json", action="store_true")
        x.add_argument("--runlog", default=runlog, help="record the run in this run log")
        x.add_argument("--no-log", action="store_true", help="do not record the run")
        x.add_argument("--private", default=pfile, metavar="PATH",
                       help="your private list: names that never go to a model off this machine")
        x.add_argument("--within-cap", action="store_true",
                       help="stop before any paid call that could pass today's daily cap (the page always says this)")

    x = ps.add_parser("advise"); asking(x)
    x.add_argument("--model", help="which model writes the advice, default the file's default")
    x.add_argument("--models", help="several, as a,b,c: each writes its own, and the run log holds them side by side")
    x.add_argument("--project", help="advise on this one project instead of the whole picture")
    x.add_argument("--top", type=int, default=7); x.add_argument("--lang", choices=["en", "ar"], default="en")
    x.add_argument("--show-prompt", action="store_true", help="print what would be sent, and send nothing")
    lfile = os.environ.get("KB_LESSONS", "work/lessons.md")
    x.add_argument("--lessons", default=lfile, help="your lessons file, which every run follows")
    x.add_argument("--no-lessons", action="store_true", help="leave your lessons out of this run, to compare")
    x = ps.add_parser("lesson", help="add one lesson, or list them")
    x.add_argument("text", nargs="*", help="the lesson, in your own words; none lists the lessons")
    x.add_argument("--lessons", default=lfile); x.add_argument("--today")
    x = ps.add_parser("check", help="is your picture ready for a model? five questions, and what your ticks say")
    x.add_argument("--json", action="store_true"); x.add_argument("--today"); x.add_argument("--runlog", default=runlog)
    x = ps.add_parser("engines", help="where your work waits: what frees the most, and how long things wait")
    x.add_argument("--json", action="store_true"); x.add_argument("--today")
    x = ps.add_parser("ideas", help="your ideas: every idea, lesson, check and book line kb has read, with its source")
    x.add_argument("--add", nargs="+", default=[], metavar="FILE", help="keep these markdown files as ideas")
    x.add_argument("--mark", nargs=2, metavar=("ROW", "STATE"), help="answer one row: useful, later, done, or none")
    x.add_argument("--show", type=int, default=7, help="how many rows to answer to show")
    x.add_argument("--json", action="store_true"); x.add_argument("--today")
    x = ps.add_parser("private", help="add a name to your private list, or list it")
    x.add_argument("text", nargs="*", help="a name or word that never goes to a model off this machine; none lists them")
    x.add_argument("--private", default=pfile, metavar="PATH")
    x = ps.add_parser("rate", help="mark which pieces of a run's advice you would act on")
    x.add_argument("run"); x.add_argument("pieces", nargs="+", help="the numbers of the pieces you would act on, or: none")
    x.add_argument("--worker", help="whose answer, when the run holds several")
    x.add_argument("--why", help="a short reason, kept with the rating")
    x.add_argument("--change", nargs=2, action="append", default=[], metavar=("N", "TEXT"),
                   help="your own version of piece N, in your words; kept with the rating")
    x.add_argument("--keep", type=int, action="append", default=[], metavar="N",
                   help="also make your change to piece N a lesson for every run")
    x.add_argument("--runlog", default=runlog); x.add_argument("--lessons", default=lfile); x.add_argument("--today")
    x = ps.add_parser("trail", help="who did what in an advice run, step by step, as a Vn-trail")
    x.add_argument("run", nargs="?", help="the run, default your newest advice run")
    x.add_argument("--all", action="store_true", help="every advice run, oldest first")
    x.add_argument("--json", action="store_true", help="one entry per line, for coding many trails")
    x.add_argument("--lang", choices=["en", "ar"], default="en"); x.add_argument("--runlog", default=runlog)
    x = ps.add_parser("page", help="one advice run as one page: every model's pieces in one list, with tick boxes")
    x.add_argument("run", nargs="?", help="the run, default your newest advice run")
    x.add_argument("--out", help="where to write it, default work/advice/RUN.html")
    x.add_argument("--lang", choices=["en", "ar"], default="en"); x.add_argument("--today")
    x.add_argument("--runlog", default=runlog)
    x.add_argument("--open", action="store_true", help="open it in your browser")
    md = sub.add_parser("models", help="the models kb may ask, and the gate")
    md.add_argument("--file", default=mfile)
    ms = md.add_subparsers(dest="mod_cmd", required=True)
    x = ms.add_parser("init"); x.add_argument("--url", default=None); x.add_argument("--force", action="store_true")
    ms.add_parser("list")
    x = ms.add_parser("check"); x.add_argument("name", nargs="?")
    x.add_argument("--allow", action="append", default=[], metavar="NAME")
    x = ms.add_parser("pick"); x.add_argument("run"); x.add_argument("name"); x.add_argument("--db", default=runlog)
    x = ms.add_parser("add", help="add a provider kb knows, ready to use with --allow")
    x.add_argument("provider", help="openai, gemini, kimi, deepseek or claude")
    x.add_argument("--as", dest="as_name", help="the name to give the entry, default the provider's")
    x.add_argument("--model", help="a different model id at that provider")
    x.add_argument("--force", action="store_true", help="write the entry again if it is there")
    ky = sub.add_parser("keys", help="your keys for paid models, kept where kb's page can use them, and its daily cap")
    ky.add_argument("action", nargs="?", choices=["list", "add", "remove", "cap"], default="list",
                    help="list (the default) shows names only; add asks for a key without showing it; remove takes "
                         "one away; cap shows or sets what the page may spend a day, in dollars")
    ky.add_argument("rest", nargs="*", help="for add and remove, the model's name (openai, gemini, kimi, deepseek, "
                                            "claude, or one in your models file); for cap, the dollars")
    ky.add_argument("--models-file", default=mfile); ky.add_argument("--runlog", default=runlog)
    ky.add_argument("--today"); ky.add_argument("--json", action="store_true")
    ag = sub.add_parser("agents", help="a register of your agents, and what in it needs a person's look")
    ag.add_argument("action", nargs="?", choices=["list", "init"], default="list",
                    help="list (the default) shows the register; init makes the file to fill in")
    ag.add_argument("--file", default=os.environ.get("KB_AGENTS", "work/agents.md"), help="your agents file")
    ag.add_argument("--models-file", default=mfile); ag.add_argument("--runlog", default=runlog)
    ag.add_argument("--private", default=pfile, metavar="PATH")
    ag.add_argument("--today"); ag.add_argument("--quiet-days", type=int, default=90)
    ag.add_argument("--json", action="store_true"); ag.add_argument("--force", action="store_true")
    bk = sub.add_parser("books", help="the frame-outer: a book title becomes its framework, a platform, features and a song")
    bk.add_argument("action", nargs="?", choices=["list", "add", "frame", "show"], default="list",
                    help="list (the default) shows your books; add puts titles on the shelf; frame frames the waiting "
                         "ones; show prints one book's frame")
    bk.add_argument("rest", nargs="*", help="for add, the titles, each in quotes; for frame, only these titles; for "
                                            "show, the title")
    bk.add_argument("--books", default=os.environ.get("KB_BOOKS", "work/books"), help="the books folder")
    bk.add_argument("--file", default=os.environ.get("KB_PICTURE", "work/picture.json"), help="the picture")
    bk.add_argument("--models-file", default=mfile); bk.add_argument("--runlog", default=runlog)
    bk.add_argument("--private", default=pfile, metavar="PATH"); bk.add_argument("--model")
    bk.add_argument("--also", action="append", default=[], metavar="NAME",
                    help="for frame: another model that reads each book too (each costs about one more book)")
    bk.add_argument("--judge", metavar="NAME", help="for frame: a model that brings the readings together into one")
    bk.add_argument("--deep", action="store_true",
                    help="for frame: send more of each card, so the uses name your real projects (costs more)")
    bk.add_argument("--allow", action="append", default=[], metavar="NAME")
    bk.add_argument("--within-cap", action="store_true",
                    help="stop before any paid call that could pass today's daily cap (the page always says this)")
    bk.add_argument("--lang", choices=["en", "ar"], default="en"); bk.add_argument("--today")
    bk.add_argument("--json", action="store_true")
    sv = sub.add_parser("serve", help="your advice runs as pages, served on this machine only")
    sv.add_argument("--port", type=int, default=8765)
    sv.add_argument("--runlog", default=runlog)
    sv.add_argument("--lessons", default=os.environ.get("KB_LESSONS", "work/lessons.md"))
    sv.add_argument("--lang", choices=["en", "ar"], default="en")
    sv.add_argument("--inbox", default=os.environ.get("KB_INBOX", "work/inbox"), help="where what you send is kept")
    sv.add_argument("--file", default=os.environ.get("KB_PICTURE", "work/picture.json"), help="the picture")
    sv.add_argument("--models-file", default=mfile,
                    help="the models the page's buttons may ask: this laptop's, and paid ones with a kept key")
    sv.add_argument("--private", default=pfile, metavar="PATH", help="your private list")
    sv.add_argument("--ledger", default=os.environ.get("KB_SCOUT", "work/scout.jsonl"), help="the scout's ledger")
    sv.add_argument("--open", action="store_true", help="open it in your browser")
    sv.add_argument("--install", action="store_true",
                    help="start kb serve by itself at every login (a systemd user service), and now")
    sv.add_argument("--uninstall", action="store_true", help="stop kb serve starting by itself")
    up = sub.add_parser("update", help="bring new kb code down from GitHub and restart kb serve, then pull your feed "
                                       "(runs every night by itself)")
    fd = sub.add_parser("feed", help="add the cards Claude wrote for you in your private kb-feed repository "
                                     "(runs every night with kb update)")
    for x in (up, fd):
        x.add_argument("--file", default=os.environ.get("KB_PICTURE", "work/picture.json"), help="the picture")
        x.add_argument("--cards", default=os.environ.get("KB_CARDS", "work/cards"), help="where copies of cards files go")
        x.add_argument("--today")
    ib = sub.add_parser("inbox", help="what you sent from the phone: posts, links, screenshots, files, voice notes")
    ib.add_argument("action", nargs="?", choices=["list", "add", "show"], default="list",
                    help="list (the default), add files from this laptop, or show one item")
    ib.add_argument("rest", nargs="*", help="for add, the files; for show, the item's name")
    ib.add_argument("--inbox", default=os.environ.get("KB_INBOX", "work/inbox"), help="the inbox folder")
    ib.add_argument("--note", help="a few words kept with what you add"); ib.add_argument("--text", help="add these words")
    ib.add_argument("--today"); ib.add_argument("--json", action="store_true")
    wr = sub.add_parser("where", help="where you were: pages, searches, AI chats and files on this laptop, newest first")
    wr.add_argument("--days", type=int, default=2, help="1 is today, 2 (the default) is since yesterday")
    wr.add_argument("--find", help="only lines with all these words, for example a word from a lost chat")
    wr.add_argument("--json", action="store_true")
    so = sub.add_parser("scout", help="read saved sources against your picture")
    so.add_argument("--file", default=os.environ.get("KB_PICTURE", "work/picture.json"), help="the picture")
    so.add_argument("--ledger", default=os.environ.get("KB_SCOUT", "work/scout.jsonl"))
    ss = so.add_subparsers(dest="scout_cmd", required=True)
    x = ss.add_parser("read"); asking(x); x.add_argument("paths", nargs="+", help="saved files, or folders of them")
    x.add_argument("--model"); x.add_argument("--again", action="store_true", help="ask again about sources read before")
    x = ss.add_parser("log"); x.add_argument("--today"); x.add_argument("--json", action="store_true")
    pr = sub.add_parser("process", help="work processes from plain speech: each person's job, joined into one process")
    ps2 = pr.add_subparsers(dest="process_cmd", required=True)
    x = ps2.add_parser("show", help="who does what, the hand-offs, joins, decision tables, checks and open questions")
    x.add_argument("notes", nargs="+", help="one file per person (.txt or .md), or folders of them")
    x.add_argument("--lang", choices=["en", "ar"], default="en"); x.add_argument("--json", action="store_true")
    x = ps2.add_parser("graph", help="write the process as a graph.json that kb walk, stats and whatif read")
    x.add_argument("notes", nargs="+"); x.add_argument("--out", default="work/process/graph.json")
    x.add_argument("--title", default="Work process")
    x = ps2.add_parser("listen", help="hear the voice notes in the inbox on this laptop and shape each into a note")
    x.add_argument("--inbox", default=os.environ.get("KB_INBOX", "work/inbox"), help="the inbox folder")
    x.add_argument("--out", default=None, help="one folder for every note, instead of one folder per map")
    x.add_argument("--maps", default=os.environ.get("KB_MAPS", "work/process/maps"),
                   help="the folder of process maps; a voice sent with 'Supply chain: buyer' goes to its map")
    x.add_argument("--as-said", action="store_true", help="without a local model, keep the words as they were said")
    x.add_argument("--lang", default="ar", help="the language spoken: ar, en, or empty to let Whisper guess")
    x.add_argument("--whisper", default="large-v3", help="the Whisper model, or a fine-tuned one by its name")
    x.add_argument("--model", default=None, help="the local model that shapes the words (default: the models "
                                                 "file's default, only if it runs on this laptop)")
    x.add_argument("--models", default=None, help="the models file")
    x.add_argument("--again", action="store_true", help="shape every heard voice note again, not only new ones")
    for cmd, say in (("map", "draw one map's page, English and Arabic, from its notes"),
                     ("draw", "hear new voice notes, shape them, and draw one map's page: listen, then map")):
        x = ps2.add_parser(cmd, help=say)
        x.add_argument("name", nargs="?", default="plant", help="the map: plant, supply chain, ...")
        x.add_argument("--maps", default=os.environ.get("KB_MAPS", "work/process/maps"), help="the folder of maps")
        x.add_argument("--title", default=None, help="the page's title in English (kept for next time)")
        x.add_argument("--title-ar", default=None, help="the page's title in Arabic (kept for next time)")
        x.add_argument("--model", default=None, help="the local model that shapes and translates")
        x.add_argument("--models", default=None, help="the models file")
        x.add_argument("--as-said", action="store_true", help="no model: keep words as said, no translation")
        x.add_argument("--rename", action="append", default=[], metavar="SAID=ENGLISH|ARABIC",
                       help="show a department under your organisation's name (kept for next time)")
        x.add_argument("--json", action="store_true")
        if cmd == "draw":
            x.add_argument("--inbox", default=os.environ.get("KB_INBOX", "work/inbox"), help="the inbox folder")
            x.add_argument("--lang", default="ar", help="the language spoken: ar, en, or empty to let Whisper guess")
            x.add_argument("--whisper", default="large-v3", help="the Whisper model")
    x = ps2.add_parser("whatif", help="what stops when one person, step or outside party stops, by the join types")
    x.add_argument("notes", nargs="+"); x.add_argument("--stop", required=True, help="a person, a step tag or an outside party")
    th = sub.add_parser("thoughts", help="layer 3: your cards, books and inbox as one map of thoughts, drawn as a city")
    th.add_argument("action", nargs="?", default="show",
                    choices=["show", "read", "ask", "gaps", "marry", "approve", "decline", "city"],
                    help="show (the default), read inbox items with a model, ask a question, gaps, marry, approve or "
                         "decline a marriage, or draw the city")
    th.add_argument("rest", nargs="*", help="for ask, the question; for marry, two thought ids; for approve and "
                                            "decline, the marriage id")
    th.add_argument("--map", default=os.environ.get("KB_THOUGHTS", "work/thoughts.json"), help="the map of thoughts")
    th.add_argument("--file", default=os.environ.get("KB_PICTURE", "work/picture.json"), help="the picture")
    th.add_argument("--inbox", default=os.environ.get("KB_INBOX", "work/inbox"), help="the inbox folder")
    th.add_argument("--books", default=os.environ.get("KB_BOOKS", "work/books"), help="the books folder")
    th.add_argument("--model", help="which model reads, answers or marries, default the models file's default")
    th.add_argument("--models-file", default=mfile); th.add_argument("--runlog", default=runlog)
    th.add_argument("--no-log", action="store_true", help="do not record the run")
    th.add_argument("--allow", action="append", default=[], metavar="NAME",
                    help="let this run send to a model that is not on this machine")
    th.add_argument("--within-cap", action="store_true",
                    help="stop before any paid call that could pass today's daily cap (the page always says this)")
    th.add_argument("--private", default=pfile, metavar="PATH")
    th.add_argument("--no-model", action="store_true", help="for ask: no model, only the nearest thoughts and sources")
    th.add_argument("--as", dest="child", help='for marry: the new thought, in your words: --as "..."')
    th.add_argument("--limit", type=int, default=10, help="for read: items read in one run")
    th.add_argument("--pairs", type=int, default=3, help="for marry: pairs a model is asked about in one run")
    th.add_argument("--again", action="store_true", help="for read: read items read before again")
    th.add_argument("--all", action="store_true", help="for show: list every thought")
    th.add_argument("--out", default="work/thoughts/city.html", help="for city: where the page goes")
    th.add_argument("--title"); th.add_argument("--lang", choices=["en", "ar"], default="en")
    th.add_argument("--today"); th.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if getattr(a, "allow", None):
        a.allow = [n.strip() for v in a.allow for n in v.split(",") if n.strip()]     # --allow a,b works too
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    def dump(x):
        print(json.dumps(x, indent=1, ensure_ascii=False))

    if a.cmd == "read":
        from .readers import get
        reader = get(a.reader)
        if a.runlog:
            from .runlog import RunLog
            log = RunLog(a.runlog)
            run = log.get(a.run) if a.run else log.start("read", label=a.reader, subject=os.path.basename(a.pdf))
            try:
                with run.step("read", worker=reader.name, version=reader.version, subject=f"page_{a.page:02d}",
                              input={"pdf": a.pdf, "page": a.page, "rotation": a.rotation}) as st:
                    res = reader.read(a.pdf, a.page, a.rotation).to_dict()
                    st.output = {"stats": res["stats"], "warnings": res["warnings"]}
            except BaseException as e:
                if not a.run:
                    run.end("failed", error=f"{type(e).__name__}: {e}")
                raise
            if not a.run:
                run.end()
            print(f"run log: {run.id}", file=sys.stderr)
        else:
            res = reader.read(a.pdf, a.page, a.rotation).to_dict()
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(res, f, indent=1)
            print(f"{a.out}: {res['stats']}")
            for wmsg in res["warnings"]:
                print("warning:", wmsg)
        else:
            dump(res)
        return 0

    if a.cmd == "log":
        return _log(a, dump)
    if a.cmd == "process":
        return _process(a, dump)
    if a.cmd == "where":
        from . import where
        data = where.gather(max(1, a.days), skip=[os.path.dirname(os.path.abspath(os.environ.get("KB_LESSONS", "work/lessons.md")))])
        if a.json:
            dump({**data, "items": where.find(data["items"], a.find) if a.find else data["items"]})
        else:
            print(where.md(data, a.find), end="")
        return 0
    if a.cmd == "update":
        from . import update
        code = 0
        try:
            print("\n".join(update.by_hand()))
        except update.UpdateError as e:
            print(f"error: {e}", file=sys.stderr)
            code = 2
        return _feed(a) or code                                # the feed is pulled even when there is no new code
    if a.cmd == "feed":
        return _feed(a)
    if a.cmd != "serve":                                     # kb serve reads the keys file again for every job
        from . import keys
        keys.fill()
    if a.cmd in ("picture", "models", "scout", "serve", "agents", "inbox", "keys", "books", "thoughts"):
        from .models import ModelError, Refused, within
        try:
            with within(_purse(a)):
                return {"picture": _picture, "models": _models, "scout": _scout, "serve": _serve,
                        "agents": _agents, "inbox": _inbox, "keys": _keys, "books": _books,
                        "thoughts": _thoughts}[a.cmd](a, dump)
        except KeyError as e:
            print(f"error: {e.args[0]}", file=sys.stderr)
            return 2
        except Refused as e:                                # the gate: nothing left this machine
            print(str(e), file=sys.stderr)
            return 3
        except ModelError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2

    from .graph import PlantGraph
    from .use import manipulation, research, statistics, synthesis
    pg = PlantGraph.load(a.graph)
    try:
        if a.cmd == "stats":
            s = statistics.stats(pg)
            dump(s) if a.json else print(statistics.to_markdown(s))
        elif a.cmd == "describe":
            print(synthesis.describe(pg))
        elif a.cmd == "research":
            q = research.questions(pg)
            dump(q) if a.json else print(research.to_markdown(q))
        elif a.cmd == "brief":
            print(synthesis.brief(pg, a.tag))
        elif a.cmd == "walk":
            from . import walk
            path = walk.write(pg, a.out, title=a.title, lang=a.lang)
            print(f"{path}: {len(pg.of_type('Equipment', 'Component', 'Instrument', 'Boundary'))} items. "
                  "Open it in a browser. It is private: it holds your plant.")
        elif a.cmd == "whatif":
            if a.action == "spof":
                dump(manipulation.single_points(pg))
            elif not a.tag:
                ap.error(f"whatif {a.action} needs a tag")
            else:
                dump(getattr(manipulation, a.action)(pg, a.tag))
        elif a.cmd == "score":
            from .scoreboard import score as sb
            t0 = time.perf_counter()
            with open(a.gold, encoding="utf-8") as f:
                res = sb.score(pg, json.load(f))
            dump(res)
            if a.runlog:
                from .runlog import RunLog
                log = RunLog(a.runlog)
                run = log.get(a.run) if a.run else log.start("score", label=a.label, subject=a.subject or a.graph)
                head = {k: v for k, v in sb.headline(res).items() if v is not None}
                run.record("score", worker=a.worker or a.label, version=a.version, subject=a.subject or a.graph,
                           input={"graph": a.graph, "gold": a.gold}, output=res, scores=head,
                           duration_ms=round((time.perf_counter() - t0) * 1000, 3))
                if not a.run:
                    for k, v in head.items():
                        run.score(k, v)
                    run.end()
                print(f"run log: {run.id}", file=sys.stderr)
            if a.log:
                print("logged:", sb.log(res, a.log, a.label, a.note))
    except KeyError as e:
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 2
    return 0


def _feed(a) -> int:
    """Pull the cards Claude wrote in your private feed into the picture. Never stops kb update."""
    from datetime import date
    from . import keys
    from .picture import feed, handoff
    today = date.fromisoformat(a.today) if a.today else date.today()
    token = keys.load().get(handoff.KEY) or os.environ.get(handoff.KEY)
    seen = os.path.join(os.path.dirname(os.path.abspath(a.file)), "feed.json")
    try:
        print("\n".join(feed.say(feed.pull(a.file, a.cards, seen, token, today))))
    except feed.FeedError as e:
        print(f"error: your feed: {e}", file=sys.stderr)
        return 2
    return 0


def _purse(a):
    """With --within-cap (the page's jobs), what this run may still spend on paid models today; else None."""
    if not getattr(a, "within_cap", False):
        return None
    from datetime import date
    from .picture import actions
    today = date.fromisoformat(a.today) if getattr(a, "today", None) else date.today()
    return actions.purse(a.models_file, a.runlog, today)


def _pairs(items: list[str]) -> dict[str, float]:
    out = {}
    for it in items:
        k, sep, v = it.partition("=")
        if not sep:
            raise SystemExit(f"--score wants NAME=VALUE, got '{it}'")
        out[k] = float(v)
    return out


def _load(path: str | None):
    if not path:
        return None
    with open(path, encoding="utf-8") as f:
        text = f.read()
    try:
        return json.loads(text)
    except ValueError:
        return text


def _picture(a, dump) -> int:
    from datetime import date
    from .picture import Picture, cards, reports
    if a.pic_cmd == "add":
        if not a.cards and not a.area:
            raise KeyError("give at least one cards file, or --area NAME")
        from .picture import changes
        pic = Picture.load(a.file) if os.path.exists(a.file) else Picture()
        day = (date.fromisoformat(a.today) if a.today else date.today()).isoformat()
        out = {"added": [], "updated": [], "unchanged": [], "changed": {}, "areas_added": [], "no_cards_in": []}
        for path in a.cards:
            with open(path, "rb") as f:
                raw = f.read()
            found = cards.parse(raw.decode("utf-8"), origin=str(path))
            if not found:
                out["no_cards_in"].append(path)
            res = pic.add(found, recorded=day, fingerprint=changes.fingerprint(raw))
            for k in ("added", "updated", "unchanged"):
                out[k] += res[k]
            for c in found:
                if c["name"] in res["updated"]:
                    vs = changes.versions(pic, c["id"])
                    out["changed"][c["name"]] = changes.line(changes.diff(vs[-2], vs[-1]))
        if out["updated"]:
            out["see"] = "kb picture changes: what changed, and what left a card. Older versions are kept."
        out["areas_added"] = [n for n in a.area if pic.add_area(n)]
        if not a.file.lower().endswith(".json"):
            raise KeyError(f"--file must be a .json file to save into, got {a.file}")
        out["saved"] = str(pic.save(a.file)); out["cards"] = len(pic.cards)
        dump(out)
        return 0
    if a.pic_cmd == "ideas":
        return _ideas(a, dump)
    if a.pic_cmd == "lesson":
        return _lesson(a)
    if a.pic_cmd == "private":
        return _private_list(a)
    if a.pic_cmd == "rate":
        return _rate(a)
    if a.pic_cmd == "page":
        return _page(a)
    if a.pic_cmd == "trail":
        return _trail(a)
    pic = Picture.load(a.file)
    today = date.fromisoformat(a.today) if getattr(a, "today", None) else None
    if a.pic_cmd == "advise":
        return _advise(a, dump, pic, today)
    if a.pic_cmd == "check":
        return _check(a, dump, pic, today)
    if a.pic_cmd == "engines":
        from .picture import engines
        r = engines.run(pic, today)
        dump(r) if a.json else print(engines.md(r), end="")
        return 0
    if a.pic_cmd == "changes":
        from .picture import changes
        project = None
        if a.project:
            found = pic.resolve(a.project)
            if len(found) != 1:
                raise KeyError(f"'{a.project}' does not name one project. The picture holds: "
                               f"{', '.join(c['name'] for c in pic.cards.values())}.")
            project = found[0]
        c = changes.changes(pic, project)
        dump(c) if a.json else print(changes.changes_md(c), end="")
        return 0
    if a.pic_cmd == "show":
        dump(reports.summary(pic))
    elif a.pic_cmd == "overlaps":
        o = reports.overlaps(pic)
        dump(o) if a.json else print(reports.overlaps_md(o))
    elif a.pic_cmd == "gaps":
        g = reports.gaps(pic, today, a.quiet_days)
        dump(g) if a.json else print(reports.gaps_md(g))
    elif a.pic_cmd == "reuse":
        r = reports.reuse(pic)
        dump(r) if a.json else print(reports.reuse_md(r))
    elif a.pic_cmd == "brief":
        b = reports.brief(pic, today)
        dump(b) if a.json else print(reports.brief_md(b))
    elif a.pic_cmd == "town":
        from .picture import town
        path = town.write(pic, a.out, today=today, title=a.title, lang=a.lang, quiet_days=a.quiet_days)
        print(f"{path}: {len(pic.cards)} projects in {len(pic.by_area())} areas. Open it in a browser. It is private: it holds your picture.")
    return 0


def _open_log(a, task: str, label: str, subject: str):
    """(log, run) for a command that asks a model, or (None, None) with --no-log."""
    if a.no_log:
        return None, None
    from .runlog import RunLog
    log = RunLog(a.runlog)
    return log, log.start(task, label=label, subject=subject)


def _advise(a, dump, pic, today) -> int:
    from datetime import date
    from . import models
    from .picture import advise as adv
    today = today or date.today()
    book = models.load(a.models_file)
    chosen = book.pick(a.models or a.model)
    project = None
    if a.project:
        found = pic.resolve(a.project)
        if len(found) != 1:
            raise KeyError(f"'{a.project}' does not name one project. The picture holds: "
                           f"{', '.join(c['name'] for c in pic.cards.values())}.")
        project = found[0]
    if not pic.cards:
        raise KeyError("the picture holds no cards yet. Add some with: kb picture add CARDS.md")
    from .picture import lessons as les
    from .picture.private import Private
    taught, old = ([], 0) if a.no_lessons else les.fit(les.read(a.lessons))
    guard = Private.load(a.private)
    plans, held_back = [], []
    for m in chosen:                                        # every destination is checked before anything is sent
        p = adv.plan(pic, m, today=today, top=a.top, lang=a.lang, project=project, lessons=taught, private=guard)
        if a.show_prompt:
            kept = f" {p.sending().partition('; ')[2]}." if p.held or p.lessons_held else ""
            print(f"--- to {m.name} ({m.model}) at {p.host}, {p.where}: {p.chars:,} characters.{kept} "
                  f"Nothing was sent.\n\n{p.system}\n\n{p.user}\n")
            continue
        if not p.lines:
            said = f"every line kb could send {m.name} is private ({p.sending().partition('; ')[2]}), so nothing was sent"
            if len(chosen) == 1:
                raise KeyError(said + ". Ask a model on this machine instead.")
            held_back.append({"worker": m.name, "model": m.model, "error": said + "."})
            continue                                        # the others still answer
        models.gate(m, a.allow, p.chars, p.sending())
        plans.append(m)
    if a.show_prompt:
        return 0
    log, run = _open_log(a, "advise", ",".join(m.name for m in chosen), pic.name(project) if project else "whole picture")
    results, failed = list(held_back), len(held_back)
    for m in plans:
        try:
            r = adv.advise(pic, m, allow=a.allow, today=today, top=a.top, lang=a.lang, project=project, lessons=taught,
                           private=guard)
        except models.ModelError as e:
            failed += 1
            results.append({"worker": m.name, "model": m.model, "error": str(e)})
            if run:
                run.record("advise", worker=m.name, version=m.model, status="failed", error=str(e),
                           cost=models.cost_of(e))
            continue
        results.append(r)
        if run:
            run.record("advise", worker=m.name, version=r["model"], subject=r["project"] or "whole picture",
                       input={"evidence": r["evidence"], "left_out": r["lines_left_out"], "lessons": r["lessons"],
                              "held": r["held"], "lessons_held": r["lessons_held"], "flagged": r["flagged"],
                              "weak_cards": r["weak_cards"]},
                       output={"advice": r["advice"], "dropped": r["dropped"], "warnings": r["warnings"]},
                       duration_ms=r["ms"], tokens_in=r["tokens_in"], tokens_out=r["tokens_out"], cost=r["cost"],
                       scores=r["scores"], where=r["where"])
    if run:
        for r in held_back:
            run.record("advise", worker=r["worker"], version=r["model"], status="failed", error=r["error"])
        run.end("failed" if failed == len(chosen) else "ok")
    if a.json:
        dump({"run": run.id if run else None, "results": results})
    else:
        if old:
            print(f"Note: {old} older lessons in {a.lessons} did not fit and were not sent. Shorten or merge some.\n")
        for r in results:
            print(f"# Advice\n\n{r['worker']} ({r['model']}) gave nothing: {r['error']}" if "error" in r else adv.advice_md(r))
            print()
        if run:
            flag = "" if os.path.abspath(a.runlog) == os.path.abspath(os.environ.get("KB_RUNLOG", "runs.db")) \
                else f" --runlog {a.runlog}"
            names = [r["worker"] for r in results if r.get("advice")]
            print(f"Recorded as {run.id} in {a.runlog}. See it as one page, tick what you would act on, and the page "
                  f"writes the commands for you:\n  kb picture page{flag} --open")
            if names:
                print("Or rate it here: paste a line, type the numbers of the pieces you would act on at its end "
                      "(or the word none), and press Enter.")
                for w in names:
                    print(f"  kb picture rate{flag} {run.id}" + (f" --worker {w}" if len(plans) > 1 else ""))
            if len(names) > 1:
                print(f"Choose the better answer with: kb models pick {run.id} followed by {' or '.join(names)}.")
    return 2 if failed == len(chosen) else 0


def _check(a, dump, pic, today) -> int:
    from .picture import check, page
    from .runlog import RunLog, query
    runs = []
    if os.path.exists(a.runlog):
        log = RunLog(a.runlog)
        try:
            runs = [page.gather(log, r["id"]) for r in query.runs(log, task="advise", limit=10_000)]
        finally:
            log.close()
    from pathlib import Path

    from .picture import ideas
    work = Path(os.path.dirname(os.path.abspath(a.file)))
    thoughts = {"rows": ideas.ledger(pic.cards, work / "ideas"), "marks": ideas.Book(work / "ideas.json").marks()}
    c = check.check(pic, runs, today, thoughts)
    dump(c) if a.json else print(check.check_md(c))
    return 0


def _ideas(a, dump) -> int:
    """kb picture ideas: add files, answer a row, or show the ledger. It lives beside the picture, in work/."""
    from datetime import date
    from pathlib import Path

    from .picture import Picture, ideas
    work = Path(os.path.dirname(os.path.abspath(a.file)))
    today = date.fromisoformat(a.today) if a.today else date.today()
    book = ideas.Book(work / "ideas.json")
    kept = []
    for path in a.add:
        with open(path, encoding="utf-8", errors="replace") as f:
            kept.append(ideas.keep_file(work / "ideas", os.path.basename(path), f.read()))
    if a.mark:
        state = "" if a.mark[1] == "none" else a.mark[1]
        book.mark(a.mark[0], state, today)
    pic = Picture.load(a.file) if os.path.exists(a.file) else None
    v = ideas.view(ideas.ledger(pic.cards if pic else {}, work / "ideas"), book, today, show=a.show)
    if a.json:
        dump({**v, "kept": kept})
    else:
        for k in kept:
            print(f"{k['name']}: {k['rows']} ideas" + ("" if k["rows"] else " (no lists under idea, lesson or check headings)"))
        print(ideas.md(v), end="")
    return 0


def _lesson(a) -> int:
    from datetime import date

    from .picture import lessons as les
    if not a.text:
        have = les.read(a.lessons)
        print(f"{len(have)} lesson{'' if len(have) == 1 else 's'} in {a.lessons}" + (":\n" + les.numbered(have) if have else
              '. Add one with: kb picture lesson "your rule, in your own words"'))
        return 0
    today = date.fromisoformat(a.today) if a.today else date.today()
    have, new = les.add(a.lessons, " ".join(a.text), today)
    _kept, old = les.fit(have)
    print(("Added. " if new else "That lesson is already there. ") + f"{len(have)} lesson{'' if len(have) == 1 else 's'} "
          f"in {a.lessons}; "
          f"every advice run follows them" + (f", except the {old} oldest, which no longer fit" if old else "") + ".")
    return 0


def _private_list(a) -> int:
    from .picture import private
    if not a.text:
        have = private.Private.load(a.private).terms
        print(f"{len(have)} name{'' if len(have) == 1 else 's'} on your private list in {a.private}"
              + (":\n" + "\n".join(f"  {t}" for t in have) if have else
                 '. Add one with: kb picture private "a name that stays on this machine"'))
        print("A model on this machine still sees them. A model anywhere else never gets a line that holds one.")
        return 0
    have, new = private.add(a.private, " ".join(a.text))
    print(("Added. " if new else "That name is already there. ") + f"{len(have)} name{'' if len(have) == 1 else 's'} "
          f"on your private list in {a.private}. No model off this machine will get a line that holds one.")
    return 0


def _rate(a) -> int:
    from .picture import rating
    from .runlog import RunLog
    if not os.path.exists(a.runlog):
        raise KeyError(f"no run log at {a.runlog} (use --runlog PATH or set KB_RUNLOG)")
    changes = []
    for k, text in a.change:
        if not k.isdigit():
            raise KeyError(f"--change takes a piece number, then your words: --change 2 \"...\", not {k!r}.")
        changes.append((int(k), text))
    log = RunLog(a.runlog)
    try:
        r = rating.rate(log, a.run, rating.pieces_from_words(a.pieces), a.worker, a.why, changes=changes, kept=a.keep)
    finally:
        log.close()
    print(f"Recorded: you would act on {len(r['act'])} of {r['n']} pieces from {r['worker']} in {r['run']} "
          f"({round(100 * r['share'])}%).")
    if r["changes"]:
        from datetime import date

        from .picture import lessons as les
        today = date.fromisoformat(a.today) if a.today else date.today()
        for k, text in r["changes"]:
            line = f"Your change to #{k}: {text}"
            if k in r["kept"]:
                les.add(a.lessons, text, today)
                line += f"\n  Kept as a lesson in {a.lessons}; every advice run follows it."
            print(line)
    print("If the loop works, the share you would act on rises run by run. Watch it with:\n"
          f"  kb log --db {a.runlog} workers --task advise --score would_act\n"
          f"or as a table at the bottom of: kb picture page\n"
          f"If a piece was wrong for a reason that will come back, teach kb once:\n"
          f"  kb picture lesson \"your rule, in your own words\"")
    return 0


def _trail(a) -> int:
    import json

    from .picture import page, trail
    from .runlog import RunLog, query
    if not os.path.exists(a.runlog):
        raise KeyError(f"no run log at {a.runlog} (use --runlog PATH or set KB_RUNLOG)")
    log = RunLog(a.runlog)
    try:
        if a.all:
            ids = [r["id"] for r in reversed(query.runs(log, task="advise", limit=100_000))]
        elif a.run:
            ids = [log.get(a.run).id]
        else:
            ids = [r["id"] for r in query.runs(log, task="advise", limit=1)]
        if not ids:
            raise KeyError(f"{a.runlog} holds no advice run yet. Make one with: kb picture advise")
        trails = [(i, trail.entries(page.gather(log, i), a.lang)) for i in ids]
    finally:
        log.close()
    for run_id, t in trails:
        if a.json:
            for e in t:
                print(json.dumps({"run": run_id, **e}, ensure_ascii=False))
        else:
            print(trail.markdown(t, run_id, a.lang))
    return 0


def _page(a) -> int:
    from datetime import date
    from pathlib import Path

    from .picture import page
    from .runlog import RunLog, query
    if not os.path.exists(a.runlog):
        raise KeyError(f"no run log at {a.runlog} (use --runlog PATH or set KB_RUNLOG)")
    log = RunLog(a.runlog)
    if a.run:
        run_id = log.get(a.run).id
    else:
        newest = query.runs(log, task="advise", limit=1)
        if not newest:
            raise KeyError(f"{a.runlog} holds no advice run yet. Make one with: kb picture advise")
        run_id = newest[0]["id"]
    from . import theme
    data = page.gather(log, run_id)
    hist = page.history(log)
    today = date.fromisoformat(a.today) if a.today else None
    record = theme.standing(page.history(log, limit=1_000_000), today)
    log.close()
    same = os.path.abspath(a.runlog) == os.path.abspath(os.environ.get("KB_RUNLOG", "runs.db"))
    out = page.write(a.out or Path("work") / "advice" / f"{run_id}.html",
                     page.build(data, hist, lang=a.lang, log_flag=None if same else a.runlog, today=today, record=record))
    n = sum(len(x["pieces"]) for x in data["answers"])
    joined = sum(len(g) > 1 for g in page.group(data["answers"]))
    who = ", ".join(x["worker"] for x in data["answers"]) or "nobody"
    print(f"{out}: {n} pieces from {who}" + (f"; {joined} idea{'s' if joined != 1 else ''} came from more than one model"
                                             if joined else "") + ".\nIt is private: it holds lines from your cards."
          + ("" if a.open else f" Open it in a browser:\n  xdg-open {out}"))
    if a.open:
        import webbrowser
        webbrowser.open(Path(out).resolve().as_uri())
    return 0


def _serve(a, dump) -> int:
    import shutil

    from .picture import serve
    if a.install or a.uninstall:
        from . import autostart
        if a.uninstall:
            print("\n".join(autostart.uninstall()))
            return 0
        args = ["--port", str(a.port), "--lang", a.lang]
        for flag, value in (("--runlog", a.runlog), ("--lessons", a.lessons), ("--inbox", a.inbox), ("--file", a.file),
                            ("--models-file", a.models_file), ("--private", a.private), ("--ledger", a.ledger)):
            args += [flag, os.path.abspath(os.path.expanduser(value))]   # the service starts in no folder of yours
        print("\n".join(autostart.install(args, a.port)))
        return 0
    kb = serve.Kb(a.runlog, a.lessons, a.port, a.lang, inbox=a.inbox, picture=a.file, models=a.models_file,
                  private=a.private, ledger=a.ledger)
    try:
        srv = serve.make(kb)
    except OSError as e:
        raise KeyError(f"port {a.port} is taken ({e.strerror}). Is kb serve already running? "
                       f"Or choose another: kb serve --port {a.port + 1}") from None
    url = f"http://127.0.0.1:{kb.port}/"
    print(f"kb serve: {url}\nOnly this laptop can open that address. Stop with Ctrl+C.\n")
    if not os.path.exists(a.runlog):
        print(f"Note: no run log at {a.runlog} yet, so the list is empty. Make a run with: kb picture advise\n")
    if shutil.which("tailscale"):
        print("To open it on your phone, run this once in another terminal (it keeps going after a restart):\n"
              f"  sudo tailscale serve --bg {kb.port}\n"
              "It prints the address to open on the phone, ending in .ts.net. Only your own devices can open it.\n"
              "To take it off your tailnet again:\n  sudo tailscale serve reset\n"
              "Never use tailscale funnel for this: that would put your cards on the internet.\n")
    else:
        print("To open it on your phone: install Tailscale on this laptop and on the phone, signed in to the same\n"
              "account, then run kb serve again for the next step.\n")
    if a.open:
        import webbrowser
        webbrowser.open(url)
    kb.start_nudges()          # phone reminders, if you turned them on in the page; nothing goes while they are off
    kb.start_links()           # links you send are opened once; links kept before this are opened now, in the back
    kb.start_updates()         # asks GitHub every six hours whether kb has new code; the page then shows Update kb
    kb.start_map_reader()      # reads what lands in the inbox into your map of thoughts, with the model on this laptop
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        srv.server_close()
    return 0


def _inbox(a, dump) -> int:
    from datetime import date
    from pathlib import Path

    from .picture import inbox as inb
    box = inb.Inbox(a.inbox)
    today = date.fromisoformat(a.today) if a.today else date.today()
    if a.action == "add":
        if not a.rest and a.text is None:
            raise KeyError("say what to add: kb inbox add and the files' paths, or --text and the words in quotes.")
        paths = [Path(x).expanduser() for x in a.rest]
        for p in paths:                                        # check them all before keeping any
            if p.is_dir():
                raise KeyError(f"{p} is a folder. Name the files in it.")
            if not p.is_file():
                raise KeyError(f"there is no file at {p}.")
            if p.stat().st_size > inb.MAX_FILE:
                raise KeyError(f"{p.name} is over {inb.MAX_FILE // (1024 * 1024)} MB, so kb cannot keep it.")
        out = [box.add_text(a.text, a.note, today)] if a.text is not None else []
        out += [box.add(p.read_bytes(), p.name, a.note, today) for p in paths]
        if a.json:
            dump(out)
            return 0
        for x in out:
            print(f"{'kept' if x['new'] else 'already here'}: {x['id']}  {x['kind']}  "
                  f"{x['name'] or x['preview'][:60]}  ({inb.say(x)})")
        if any(x.get("text_file") for x in out):
            print(f"\nTo look for chances in what kb read, against your picture:\n  kb scout read {Path(a.inbox) / 'text'}")
        return 0
    if a.action == "show":
        if len(a.rest) != 1:
            raise KeyError("name one item: kb inbox show and the item's name from the list kb inbox prints.")
        item = box.get(a.rest[0])
        text = box.text(item)
        if a.json:
            dump({**item, "text": text})
            return 0
        print(f"{item['id']}: a {item['kind']}{' called ' + item['name'] if item['name'] else ''}, "
              f"{item['size']:,} bytes, received {item['received']} from the {item['via']}.")
        print(f"Kept at {Path(a.inbox) / item['file']}. {inb.say(item).capitalize()}"
              + (f" ({item['why']})" if item.get("why") else "") + ".")
        for n in item.get("notes", []):
            print(f"Note, {n['on']}: {n['text']}")
        if text:
            print("\n" + text, end="" if text.endswith("\n") else "\n")
        return 0
    items = box.items()
    dump(items) if a.json else print(inb.list_md(items, a.inbox), end="")
    return 0


def _keys(a, dump) -> int:
    """kb keys: keep a key where the page can use it, never showing it; list names only; set the page's daily cap."""
    import getpass
    from datetime import date
    from . import keys, models
    from .models import config
    from .picture import actions
    rest = [re.sub("[\u200e\u200f\u2066-\u2069]", "", x).strip() for x in a.rest]   # copied from the Arabic page
    today = date.fromisoformat(a.today) if a.today else date.today()
    if a.action == "cap":
        if not rest:
            book = models.load(a.models_file)
            try:
                said = f"Spent today: ${actions.spent(a.runlog, today):.2f}."
            except actions.Unreadable as e:
                said = str(e)
            print(f"The page may spend ${book.cap:.2f} a day on paid models. {said}\n"
                  "To change it, type kb keys cap followed by the dollars a day.")
            return 0
        try:
            dollars = float(rest[0].lstrip("$"))
        except ValueError:
            raise KeyError(f"'{rest[0]}' is not an amount of dollars.") from None
        cap = config.set_cap(a.models_file, dollars)
        print(f"Done. The page may now spend up to ${cap:.2f} a day on paid models."
              + (" At $0 it asks only the models on this laptop." if cap == 0 else ""))
        return 0
    try:
        book = models.load(a.models_file)
    except KeyError:
        if a.action != "add":
            raise
        book = None                                     # no models file yet: kb keys add writes one
    if a.action == "list":
        c = actions.choose(a.models_file, a.runlog, today)
        why = dict(c["out"])
        rows = []
        for m in book.models.values():
            if models.allowed(m):
                continue
            rows.append({"model": m.name, "variable": m.key_env, "key": keys.have(m.key_env) or "none",
                         "page_asks": m.name in c["paid"], "why_not": why.get(m.name)})
        used = {m.key_env for m in book.models.values()} | {"KB_GITHUB_TOKEN"}
        spare = [n for n in keys.names() if n not in used]
        if a.json:
            dump({"file": str(keys.path()), "models": rows, "unused_keys": spare, "spent_today": c["spent"],
                  "cap": c["cap"]})
            return 0
        from .picture.serve import reason
        print(f"Keys file: {keys.path()} (only you can read it; kb never prints a key)")
        for r in rows:
            if r["key"] == "terminal":
                said = (f"key in this terminal only, so the page cannot use it. Keep it with: kb keys add {r['model']}")
            elif r["page_asks"]:
                said = f"key kept as {r['variable']}. The page asks it."
            else:
                said = (f"key kept as {r['variable']}. " if r["key"] == "kept" else "") + \
                    reason("en", r["why_not"] or "no_key", r["model"]) + "."
            print(f"- {r['model']}: {said[0].upper() + said[1:]}")
        if not rows:
            print("Your models file names no paid model yet. Add one with kb keys add followed by openai, gemini, "
                  "kimi, deepseek or claude.")
        if spare:
            print(f"Kept, but no model uses them: {', '.join(spare)}.")
        if "KB_GITHUB_TOKEN" in keys.names():
            print("- github: key kept. Send to Claude on the page can open build issues.")
        print(c["unreadable"] if c.get("unreadable") else
              f"Spent today on paid models: ${c['spent']:.2f} of your ${c['cap']:.2f} a day.")
        return 0
    if len(rest) != 1:
        held = ", ".join(book.models) if book else "no models file yet"
        raise KeyError(f"say which model: kb keys {a.action} followed by its name. Your models file holds: {held}.")
    name = rest[0]
    if name.lower() == "github":
        return _github_key(a.action)
    if a.action == "remove":
        var = book.models[name].key_env if name in book.models else name if name in keys.names() else None
        if not var:
            raise KeyError(f"no model called '{name}' in {a.models_file}, and no key kept by that name.")
        if keys.drop(var):
            sharing = [m.name for m in book.models.values() if m.key_env == var]
            print(f"Removed {var} from {keys.path()}. The page stops asking {', '.join(sharing) or name}.")
        else:
            print(f"{keys.path()} keeps no {var}, so nothing changed.")
        return 0
    if book and name in book.models:
        if config.fill_price(a.models_file, name):
            book = models.load(a.models_file)
            print(f"kb now knows {name}'s price: ${book.models[name].price_in:g} in and "
                  f"${book.models[name].price_out:g} out per million tokens. It wrote that into {a.models_file}.")
        m = book.models[name]
    elif name in config.PRESETS:
        m, preset = config.add_preset(a.models_file, name)
        print(f"Added '{m.name}' to {a.models_file}: {m.model}.\n{preset['data']}\n")
        book = models.load(a.models_file)
    else:
        raise KeyError(f"no model called '{name}' in {a.models_file}, and kb has no ready entry for it. "
                       f"kb knows: {', '.join(config.PRESETS)}.")
    if not m.key_env:
        raise KeyError(f"'{m.name}' names no key variable in {a.models_file}, so there is no key to keep for it.")
    page = (config.PRESETS.get(name) or {}).get("key_page")
    if page:
        print(f"Get a key at {page}")
    print(f"Paste the key for {m.name} and press Enter. Nothing shows while you paste, on purpose: the key stays off "
          f"the screen and out of your shell history.")
    try:
        value = getpass.getpass("Key: ")
    except (EOFError, KeyboardInterrupt):
        print()
        raise KeyError("no key was pasted, so nothing was saved.") from None
    f = keys.put(m.key_env, value)
    print(f"Kept as {m.key_env} in {f}. Only you can read that file, and kb never prints the key.")
    if models.allowed(m):
        print(f"{m.name} is on this laptop or your network, so the page asks it anyway.")
    elif m.price_in is None or m.price_out is None:
        print(f"kb does not know {m.name}'s price, so the page leaves it out until its entry in {a.models_file} has "
              f"price_in and price_out (dollars per million tokens). A command with --allow {m.name} still uses it.")
    elif m.protocol == "anthropic" and importlib.util.find_spec("anthropic") is None:
        print(f"{m.name} needs the Anthropic SDK before anything can ask it. Install it with:\n"
              f"  pip install -e \".[key]\"")
    else:
        print(f"The page now asks {m.name} beside your models on this laptop, up to ${book.cap:.2f} a day for all "
              f"paid models together. There is nothing to restart.")
    print(f"Check that it answers (this sends only a test question):\n  kb models check {m.name} --allow {m.name}")
    return 0


def _github_key(action: str) -> int:
    """kb keys add github: the key Send to Claude uses to open an issue in kb's repository. Never shown."""
    import getpass
    from . import keys
    from .picture import handoff
    if action == "remove":
        print(f"Removed {handoff.KEY}. Send to Claude stops." if keys.drop(handoff.KEY)
              else "No GitHub key was kept, so nothing changed.")
        return 0
    print(f"Make a key at {handoff.KEY_PAGE}\n"
          f"  Repository access: Only select repositories, then {handoff.repo().split('/')[-1]}\n"
          f"  Permissions: Issues, Read and write (nothing else)\n"
          f"Paste the key and press Enter. Nothing shows while you paste, on purpose.")
    try:
        value = getpass.getpass("Key: ")
    except (EOFError, KeyboardInterrupt):
        print()
        raise KeyError("no key was pasted, so nothing was saved.") from None
    v = value.strip()
    if not v.startswith(("github_pat_", "ghp_")):
        hint = (" That looks like a Claude key: it belongs in the repository's ANTHROPIC_API_KEY secret, not here."
                if v.startswith("sk-ant-") else "")
        raise KeyError(f"that is not a GitHub key: a GitHub key starts with github_pat_.{hint} Make one at "
                       f"{handoff.KEY_PAGE}. Nothing was saved.")
    f = keys.put(handoff.KEY, value)
    print(f"Kept as {handoff.KEY} in {f}. Only you can read that file, and kb never prints the key.\n"
          f"Send to Claude on the page now opens an issue in {handoff.repo()}. Nothing to restart.")
    return 0


def _models(a, dump) -> int:
    from . import models
    from .models import config
    if a.mod_cmd == "init":
        if os.path.exists(a.file) and not a.force:
            raise KeyError(f"{a.file} is already there. Edit it, or add --force to write it again.")
        url = (a.url or config.LOCAL_URL).rstrip("/")
        probe = config.Model("probe", "openai", url, "probe", timeout=5)
        found, note = [], ""
        if models.place(url)[1] == models.HERE:
            try:
                found = models.offered(probe)
            except models.ModelError:
                note = (f"No runtime answered at {url}, so the file names no local model yet. Start your runtime "
                        f"and run this again with --force, or put a model's name in by hand.")
        else:
            note = f"{url} is not this machine, so kb did not ask it what it has. Fill the model name in by hand."
        os.makedirs(os.path.dirname(a.file) or ".", exist_ok=True)
        with open(a.file, "w", encoding="utf-8") as f:
            json.dump(config.example(found, url), f, indent=1)
            f.write("\n")
        print(f"{a.file} written" + (f" with {len(found[:6])} local models from {url}: {', '.join(found[:6])}." if found else "."))
        if note:
            print(note)
        print("It holds no key and never should. The \"key\" entry is used only when a run says --allow key.")
        return 0
    if a.mod_cmd == "add":
        m, preset = config.add_preset(a.file, a.provider, a.as_name, a.model, a.force)
        host, where = models.place(m.url)
        print(f"Added '{m.name}' to {a.file}: {m.model} at {host} ({where}).\n{preset['data']}\n\n"
              f"1. Get a key at {preset['key_page']}\n"
              f"2. Put it in its own variable. Run this, then paste the key and press Enter. Nothing shows while\n"
              f"   you paste, on purpose: the key stays off the screen and out of your shell history.\n"
              f"   read -rs {m.key_env} && export {m.key_env}\n"
              f"   It lasts until this terminal closes. Never paste a key into a file in this folder, or into a chat.\n"
              f"3. Check that it answers (this sends only a test question):\n"
              f"   kb models check {m.name} --allow {m.name}\n"
              f"4. Ask it beside your other models, for example:\n"
              f"   kb picture advise --models local,{m.name} --allow {m.name}")
        return 0
    book = models.load(a.file)
    if a.mod_cmd == "list":
        rows = []
        for m in book.models.values():
            host, where = models.place(m.url)
            rows.append({"name": m.name, "default": m.name == book.default, "model": m.model, "host": host,
                         "where": where, "asked_freely": models.allowed(m), "protocol": m.protocol,
                         "key_from": m.key_env, "budget_chars": m.budget})
        dump(rows)
        return 0
    if a.mod_cmd == "check":
        out, bad = [], 0
        for m in ([book.get(a.name)] if a.name else book.models.values()):
            host, where = models.place(m.url)
            row = {"name": m.name, "model": m.model, "host": host, "where": where}
            if not models.allowed(m, a.allow):
                row["result"] = f"not asked: it is not on this machine. To check it, add --allow {m.name}"
                out.append(row)
                continue
            try:
                if m.protocol == "openai":
                    have = models.offered(m, a.allow)
                    row["runtime_offers"] = have
                    names = {h.removeprefix("models/") for h in have}       # Gemini writes "models/gemini-4-argon"
                    if not ({m.model, f"{m.model}:latest", m.model.removesuffix(":latest")} & names):
                        row["note"] = f"the runtime does not list '{m.model}'"
                ans = models.ask(m, "You are a connection test.", "Reply with the single word: ready", allow=a.allow,
                                 sending="a connection test, nothing of yours")
                row.update(result="answered", said=ans.text.strip()[:60], ms=ans.ms, answered_by=ans.model)
            except models.ModelError as e:
                bad += 1
                row["result"] = f"failed: {e}"
                if " 429" in str(e) and "quota" in str(e).lower():
                    row["why"] = ("the key works, but its account has no quota left for this model. On Gemini that "
                                  "usually means the free tier: set up billing on the key's project, then check again")
                elif " 402" in str(e):
                    row["why"] = "the key works, but its account has no money in it. Top it up, then check again"
            out.append(row)
        dump(out)
        return 1 if bad else 0
    if a.mod_cmd == "pick":
        from .picture import rating
        from .runlog import RunLog
        if not os.path.exists(a.db):
            raise KeyError(f"no run log at {a.db} (use --db PATH or set KB_RUNLOG)")
        log = RunLog(a.db)
        r = rating.pick(log, a.run, a.name)
        log.close()
        print(f"Recorded: {a.name} was picked over {', '.join(r['over']) or 'no other'} in {r['run']}. "
              f"See the standing with: kb log --db {a.db} workers --score picked")
        return 0
    return 0


def _agents(a, dump) -> int:
    from datetime import date

    from . import agents, models
    from .picture.private import Private
    if a.action == "init":
        path = agents.init(a.file, a.force)
        print(f"{path}: ready to fill in, one block per agent. It is private: keep it out of any repository.\n"
              f"Then see the register with: kb agents" + (f" --file {a.file}" if a.file != "work/agents.md" else ""))
        return 0
    today = date.fromisoformat(a.today) if a.today else date.today()
    mine = agents.read(a.file)
    kb = agents.from_models(models.load(a.models_file), agents.last_runs(a.runlog)) \
        if os.path.exists(a.models_file) else []
    every = mine + kb
    found = agents.review(every, today, Private.load(a.private), a.quiet_days)
    dump(agents.as_json(every, found)) if a.json else print(agents.register_md(every, found, today, a.file))
    return 0


def _books(a, dump) -> int:
    """kb books: the frame-outer's shelf. Titles in, each book's framework, platform, features and song out."""
    from datetime import date

    from . import models
    from .picture import Picture, books
    from .picture.private import Private
    today = date.fromisoformat(a.today) if a.today else date.today()
    shelf = books.Shelf(a.books)
    if a.action == "add":
        if not a.rest:
            raise KeyError('give the titles, each in quotes, for example: kb books add "Algorithms to Live By"')
        new = shelf.add(a.rest, today, via="laptop")
        print(f"On the shelf: {len(new)} new" + (f" ({'; '.join(new)})" if new else "") +
              f". Waiting to be framed: {len(shelf.waiting())}.")
        if new:
            print("Frame them from the page (Your books, Frame them out), or here with: kb books frame")
        return 0
    if a.action == "show":
        title = " ".join(a.rest)
        key = books.slug(title)
        f = shelf.frame(key)
        if not f:
            raise KeyError(f"no frame for '{title}' yet. See your books with: kb books")
        dump(f) if a.json else print(books.md(f["title"], f, f.get("worker", "?"), f.get("framed", "?")), end="")
        return 0
    if a.action == "frame":
        book = models.load(a.models_file)
        m = book.get(a.model)
        pic = Picture.load(a.file) if os.path.exists(a.file) else None
        cards = pic.cards if pic else {}
        from .picture.advise import guard_for
        guard = guard_for(pic, Private.load(a.private)) if pic else Private.load(a.private)
        from .runlog import RunLog
        log = RunLog(a.runlog)
        try:
            also = [book.get(n.strip()) for x in a.also for n in x.split(",") if n.strip()]
            r = books.frame_waiting(shelf, os.path.join(os.path.dirname(os.path.abspath(a.books)), "ideas"), cards, m,
                                    guard, today, a.lang, a.allow, log,
                                    only=a.rest or None, also=also, judge=book.get(a.judge) if a.judge else None,
                                    deep=a.deep)
        finally:
            log.close()
        if a.json:
            dump(r)
            return 0 if not r["books"] or any(b["status"] == "framed" for b in r["books"]) else 2
        if not r["books"]:
            print("No book waits to be framed. Put one on the shelf with: kb books add, then the title in quotes.")
            return 0
        for b in r["books"]:
            if b["status"] == "failed":
                print(f"- {b['title']}: not framed. {b['error']}")
            elif not b["known"]:
                print(f"- {b['title']}: {b.get('by') or m.name} does not know this book well enough, so it made nothing up.")
            else:
                print(f"- {b['title']}: framed. {b['ideas']} lines are now in Your ideas, {b['features']} of them "
                      f"features for your platforms." + (f" Cost ${b['cost']:.4f}." if b.get("cost") else ""))
        if r["left"]:
            print(f"{r['left']} more wait; kb frames up to {books.MAX_A_RUN} a time. Run it again for the rest.")
        return 0
    rows = shelf.items()
    if a.json:
        dump([{"key": k, **v} for k, v in rows])
        return 0
    if not rows:
        print('Your shelf is empty. Add a book with: kb books add "Algorithms to Live By"')
        return 0
    for k, v in rows:
        print(f"- {v['title']}  ({v.get('status')}, added {v.get('added')})")
    return 0


def _scout(a, dump) -> int:
    from datetime import date
    from . import models, scout
    from .picture import Picture
    today = date.fromisoformat(a.today) if a.today else date.today()
    ledger = scout.Ledger(a.ledger)
    if a.scout_cmd == "log":
        rows = ledger.rows()
        dump({"open": scout.open_now(rows, today), "rows": rows}) if a.json else print(scout.log_md(rows, today))
        return 0
    pic = Picture.load(a.file)
    if not pic.cards:
        raise KeyError("the picture holds no cards yet. Add some with: kb picture add CARDS.md")
    m = models.load(a.models_file).get(a.model)
    files = scout.sources(a.paths)
    if not files:
        raise KeyError(f"no .txt, .md or .html file in: {', '.join(a.paths)}")
    from .picture.private import Private
    guard = Private.load(a.private)
    chars = sum(min(len(scout.read_source(f)), m.budget) for f in files)
    models.gate(m, a.allow, chars, scout.sending(len(files), scout.held(pic, m, guard)))   # before any run or line
    log, run = _open_log(a, "scout", m.name, f"{len(files)} sources")
    rows = scout.watch(pic, files, m, ledger, allow=a.allow, today=today, again=a.again, private=guard)
    if run:
        for r in rows:
            if r.get("seen_before") or "ms" not in r and r["verdict"] != "error":
                continue
            v = r["verdict"]
            run.record("read", worker=m.name, version=r.get("model") or m.model, subject=os.path.basename(r["source"]),
                       status="failed" if v == "error" else "ok", error=r.get("reason") if v == "error" else None,
                       output={k: r.get(k) for k in ("verdict", "what", "for", "quote", "deadline", "reason", "notes")},
                       duration_ms=r.get("ms"), tokens_in=r.get("tokens_in"), tokens_out=r.get("tokens_out"),
                       cost=r.get("cost"), scores=None if v == "error" else {
                           "said_chance": float(v in ("opportunity", "unchecked", "closed")),
                           "confirmed": float(v in ("opportunity", "closed"))})
        run.end()
    if a.json:
        dump({"run": run.id if run else None, "rows": rows})
    else:
        print(scout.scout_md(rows, today))
        print(f"\nEvery reading is kept in {a.ledger}. See it all with: kb scout log")
    return 0


def _log(a, dump) -> int:
    from .runlog import RunLog, query
    if a.log_cmd not in ("start",) and not os.path.exists(a.db):
        print(f"error: no run log at {a.db} (use --db PATH or set KB_RUNLOG)", file=sys.stderr)
        return 2
    log = RunLog(a.db)
    try:
        if a.log_cmd == "runs":
            dump(query.runs(log, a.task, a.limit))
        elif a.log_cmd == "show":
            dump(query.show(log, a.run, a.payloads))
        elif a.log_cmd == "workers":
            dump(query.workers(log, a.task, a.score))
        elif a.log_cmd == "compare":
            dump(query.compare(log, a.base, a.challenger))
        elif a.log_cmd == "failures":
            dump(query.failures(log))
        elif a.log_cmd == "export":
            rows = query.export(log, a.run)
            if a.out:
                with open(a.out, "w", encoding="utf-8") as f:
                    f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
                print(f"{a.out}: {len(rows)} records")
            else:
                for r in rows:
                    print(json.dumps(r, ensure_ascii=False))
        elif a.log_cmd == "start":
            print(log.start(a.task, a.label, a.subject).id)
        elif a.log_cmd == "end":
            run = log.get(a.run)
            for k, v in _pairs(a.score).items():
                run.score(k, v)
            run.end(a.status, a.error)
        elif a.log_cmd == "step":
            print(log.get(a.run).record(
                a.name, worker=a.worker, version=a.version, subject=a.subject, duration_ms=a.ms,
                tokens_in=a.tokens_in, tokens_out=a.tokens_out, cost=a.cost, status=a.status, error=a.error,
                input=_load(a.input_file), output=_load(a.output_file), scores=_pairs(a.score)))
    except KeyError as e:
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 2
    return 0

def _process(a, dump) -> int:
    from . import process
    if a.process_cmd == "listen":
        return _listen(a, dump)
    if a.process_cmd in ("map", "draw"):
        return _draw(a, dump)
    try:
        pr = process.join(process.read_all(a.notes))
        if a.process_cmd == "show":
            if a.json:
                dump(process.to_graph(pr))
            else:
                print(process.to_markdown(pr, a.lang))
        elif a.process_cmd == "graph":
            from pathlib import Path
            out = Path(a.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(process.to_graph(pr, a.title), indent=1, ensure_ascii=False), encoding="utf-8")
            print(f"{out}: {len(pr.people)} people, {len(pr.pipes)} hand-offs, {len(pr.questions)} questions. "
                  f"Walk it with: kb walk {out} --out work/process/walk.html. It is private: it holds what people said.")
        else:
            dump(process.whatif(pr, a.stop))
    except (KeyError, FileNotFoundError) as e:
        print(f"error: {e.args[0] if isinstance(e, KeyError) else e}", file=sys.stderr)
        return 2
    return 0


def _shaper(a):
    """The local model that shapes and translates, and a note when there is none."""
    from . import models
    from .process import listen as ls
    try:
        book = models.load(a.models or os.environ.get("KB_MODELS", "work/models.json"))
        m = ls.pick_local(book, a.model)
    except (KeyError, FileNotFoundError, ValueError) as e:
        return None, f"no models file kb can read ({e.args[0] if e.args else e})"
    if m is None:
        return None, "the models file names no model on this laptop (Ollama)"
    if not ls.local(m):
        return None, f"'{m.name}' is not on this laptop, and your colleagues' words stay here"
    return m, ""


def _listen(a, dump, quiet: bool = False) -> int:
    from pathlib import Path

    from .picture.inbox import Inbox
    from .process import listen as ls
    say = (lambda *x, **k: None) if quiet else print
    if not Path(a.inbox).is_dir():
        print(f"error: no inbox at {a.inbox}. Send the voice notes to kb first.", file=sys.stderr)
        return 2
    m, why = _shaper(a)
    if m is None and not a.as_said:
        say(f"note: {why}. kb will hear the voices, then stop before shaping them.")
    inbox = Inbox(a.inbox)
    todo = len(ls.waiting(inbox))
    if todo:
        say(f"Hearing {todo} voice note(s) with Whisper {a.whisper}. The first time, Whisper downloads its model "
            f"(about 3 GB), then it runs on this laptop only.")
    maps = not getattr(a, "out", None)
    try:
        r = ls.listen(inbox, a.maps if maps else a.out, None, a.lang, m, a.whisper, getattr(a, "again", False),
                      maps=maps, as_said=a.as_said)
    except ls.NoShaper as e:
        print(f"error: {e.args[0]} Check it with: ollama list", file=sys.stderr)
        return 4                                      # 3 means a paid model was refused; this is a local one missing
    except KeyError as e:
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 2
    a._listened = r
    if not r["heard"] and not r["notes"]:
        say("No voice note waits in the inbox, and every one heard before already has its note. Send voice notes "
            "with Share to kb, or shape them all again with --again.")
        return 0
    say(f"Heard {len(r['heard'])} new voice note(s). Wrote {len(r['notes'])} note(s).")
    for n in r["notes"]:
        say(f"- {n['role'] or 'role not known'}: {n['note_file']}" + (f" ({n['why']})" if n["why"] else ""))
    if r["notes"] and maps and a.process_cmd == "listen":
        say("Read and correct them if you like, then draw the map's page (English and Arabic):\n"
            "  kb process map plant")
    elif r["notes"] and a.process_cmd == "listen":
        say(f"Read and correct them, then: kb process show {r['out']} --lang ar")
    return 0


def _draw(a, dump) -> int:
    """kb process map / draw: one map's page, English and Arabic, from the notes in its folder."""
    from pathlib import Path

    from . import process
    from .process import listen as ls
    from .process import mapsite
    if a.process_cmd == "draw":
        a.out, a.again = None, False
        code = _listen(a, dump, quiet=a.json)
        if code:
            return code
        if not a.json:
            print("Now drawing the page; with a local model it also translates, which takes a few minutes.")
    folder = Path(a.maps) / ls.slug(a.name)
    notes = folder / "notes"
    if not notes.is_dir() or not any(notes.iterdir()):
        print(f"error: no notes for the map '{a.name}' in {notes}. Send voice notes with a note like "
              f"'{a.name}: your role', then run: kb process draw {ls.slug(a.name)}", file=sys.stderr)
        return 2
    keep = folder / "map.json"
    meta = json.loads(keep.read_text(encoding="utf-8")) if keep.exists() else {}
    meta["title"] = a.title or meta.get("title") or a.name[:1].upper() + a.name[1:]
    meta["title_ar"] = a.title_ar or meta.get("title_ar") or ""
    names = meta.get("names") or {}
    for r in a.rename:
        said, _, shown = r.partition("=")
        if not said.strip() or not shown.strip():
            print(f"error: --rename takes SAID=ENGLISH|ARABIC, not: {r}", file=sys.stderr)
            return 2
        en, _, ar = shown.partition("|")
        names[said.strip()] = {"en": en.strip(), "ar": ar.strip()}
    meta["names"] = names
    m, why = (None, "") if a.as_said else _shaper(a)
    pr = process.join(process.read_all([notes]))
    from datetime import date
    meta["made"] = {"date": date.today().isoformat(), "model": m.name if m else "",
                    "from": "voice notes, Whisper speech recognition on this laptop"}
    html = mapsite.page(pr, meta["title"], meta["title_ar"], mapsite.translator(m) if m else None, names, meta["made"])
    (folder / "map.html").write_text(html, encoding="utf-8")
    (folder / "graph.json").write_text(json.dumps(process.to_graph(pr, meta["title"]), indent=1, ensure_ascii=False),
                                       encoding="utf-8")
    keep.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    s = mapsite.summary(pr)
    out = {"map": ls.slug(a.name), "page": str(folder / "map.html"), "translated_by": m.name if m else "",
           **s["counts"], "heard": len(getattr(a, "_listened", {}).get("heard", []))}
    if a.json:
        dump(out)
        return 0
    print(f"{out['page']}: {s['counts']['dept']} departments, {s['counts']['pipes']} hand-offs, "
          f"{s['counts']['q']} questions. " + (f"Translated on this laptop by {m.name}." if m else
                                               f"Not translated ({why or 'kept as said'})."))
    print(f"Open it in kb's page under Process maps, or here: xdg-open {out['page']}")
    return 0


def _thoughts(a, dump) -> int:
    """kb thoughts: layer 3. Your cards, books and inbox as one map of thoughts; answers with sources; the city."""
    from datetime import date

    from . import models, thoughts
    from .picture import Picture
    from .picture.inbox import Inbox
    from .picture.private import Private
    from .thoughts import ask as tk_ask
    from .thoughts import read as tk_read
    from .thoughts import store as tk
    today = date.fromisoformat(a.today) if a.today else date.today()
    m = tk.Map(a.map)
    pic = Picture.load(a.file) if os.path.exists(a.file) else None
    inbox = Inbox(a.inbox) if os.path.isdir(a.inbox) else None
    got = tk.gather(m, pic, a.books, inbox, today)              # what arrived since last time, linked at once
    m.save()
    arrived = (f"New on the map: {got['new']} thoughts, {got['links']} word links." if got["new"] else "")

    def guard():
        from .picture.advise import guard_for
        g = Private.load(a.private)
        return guard_for(pic, g) if pic else g

    def logged(task: str, label: str, subject: str):
        if a.no_log:
            return None, None
        from .runlog import RunLog
        log = RunLog(a.runlog)
        return log, log.start(task, label=label, subject=subject)

    if a.action == "show":
        s = tk.summary(m)
        if a.json:
            dump({**s, "thoughts_list": list(m.live().values())} if a.all else s)
            return 0
        if arrived:
            print(arrived)
        if not s["thoughts"]:
            print("The map holds no thought yet. Add cards (kb picture add), frame a book (kb books frame) or send "
                  "something to your inbox, then run kb thoughts again.")
        else:
            print(f"{s['thoughts']} thoughts in {len(s['subjects'])} subjects"
                  + (f" ({s['left']} more have left their card and are kept)" if s["left"] else "") + ".")
            for subj, n in s["subjects"].items():
                print(f"- {subj}: {n}")
            print("Kinds: " + ", ".join(f"{n} {r}" for r, n in s["roles"].items() if n) + ".")
            print("Joins: " + (", ".join(f"{n} {k}" + (" (word match)" if k == tk.HINT else "")
                                         for k, n in s["links"].items() if n) or "none yet") + ".")
            if s["married"] or s["waiting"]:
                print(f"Marriages: {s['married']} approved, {s['waiting']} waiting for your yes (kb thoughts marry).")
            waits = len(tk_read.waiting(m))
            if waits:
                print(f"{waits} inbox items wait for a model to read them: kb thoughts read")
        if a.all:
            for t in sorted(m.live().values(), key=lambda t: (t["subject"].lower(), t["id"])):
                print(f"  {t['id']}  [{t['subject']} · {t['role']}] {t['text']}")
        return 0

    if a.action == "gaps":
        g = tk.gaps(m)
        if a.json:
            dump(g)
            return 0
        say = lambda t: f"{t['id']}  {t['text']}"
        sections = (("Inbox items waiting for a model to read them (kb thoughts read)",
                     [s.get("title") or s["id"] for s in g["waits_model"]]),
                    ("Screenshots and voice notes waiting for a reader on this laptop",
                     [f"{s.get('title')} ({s.get('why')})" for s in g["waits_reader"]]),
                    ("Books on the shelf, not yet framed (kb books frame)", [s.get("title") for s in g["waits_frame"]]),
                    ("Thoughts that contradict each other: which one holds?",
                     [f"{m.thoughts[ln['a']]['text']}  <->  {m.thoughts[ln['b']]['text']}" for ln in g["contradictions"]]),
                    ("Needs nothing on the map helps yet", [say(t) for t in g["needs_alone"]]),
                    ("Subjects with only one source", g["thin"]),
                    ("Thoughts joined to nothing", [say(t) for t in g["alone"]]),
                    ("Marriages waiting for your yes (kb thoughts marry)", [f"{r['id']}  {r['child']}" for r in g["marriages"]]))
        shown = False
        for head, items in sections:
            if items:
                shown = True
                print(f"## {head}")
                print("\n".join(f"- {x}" for x in items) + "\n")
        if not shown:
            print("No gaps found. The map is small, or it is in good shape.")
        return 0

    if a.action in ("approve", "decline"):
        if len(a.rest) != 1:
            raise KeyError(f"say which marriage: kb thoughts {a.action} m1a2b3c4 (see them with: kb thoughts marry)")
        if a.action == "approve":
            tid = tk.approve(m, a.rest[0], today)
            m.save()
            print(f"Approved. The new thought {tid} stands in {tk.MARRIED_SUBJECT}: {m.thoughts[tid]['text']}")
        else:
            tk.decline(m, a.rest[0], today)
            m.save()
            print(f"Declined. {a.rest[0]} is kept as declined and will not be proposed again.")
        return 0

    if a.action == "city":
        from .thoughts import city
        path = city.write(m, a.out, today=today, lang=a.lang, title=a.title)
        print(f"{path}: {len(m.live())} thoughts in {len(m.subjects())} districts. Open it in a browser. "
              "It is private: it holds your thoughts.")
        return 0

    if a.action == "ask" and a.no_model:
        r = tk_ask.find(m, " ".join(a.rest))
        if a.json:
            dump(r)
            return 0
        if not r["thoughts"]:
            print("The map holds no thought near that question.")
        for t in r["thoughts"]:
            print(f"- {t['text']}\n  {t['id']} · {t['subject']} · from {t['source']}")
        if r["missing_words"]:
            print(f"\nWords of your question the map does not hold: {', '.join(r['missing_words'])}")
        return 0

    if a.action == "marry" and (a.rest or a.child):
        if len(a.rest) != 2 or not a.child:
            raise KeyError('marry two thoughts in your own words: kb thoughts marry T1 T2 --as "the new thought"')
        tid = tk.marry_by_hand(m, a.rest[0], a.rest[1], a.child, today)
        m.save()
        print(f"Married. You wrote it, so it needs no approval: {tid} stands in {tk.MARRIED_SUBJECT}.")
        return 0

    if a.action == "marry" and not a.model:
        waiting = tk.gaps(m)["marriages"]
        pairs = tk.candidates(m, 10)
        if a.json:
            dump({"waiting": waiting, "pairs": pairs})
            return 0
        if waiting:
            print("## Waiting for your yes")
            for r in waiting:
                print(f"- {r['id']}  {r['child']}\n    from: {m.thoughts[r['a']]['text']}\n    and:  "
                      f"{m.thoughts[r['b']]['text']}" + (f"\n    why: {r['why']}" if r.get("why") else "")
                      + "".join(f"\n    check: {n}" for n in r.get("notes", [])))
            print("Approve with: kb thoughts approve ID. Decline with: kb thoughts decline ID.\n")
        if pairs:
            print("## Pairs that could marry")
            for c in pairs:
                print(f"- {c['a']} + {c['b']}  ({c['kind']}" + (f": {', '.join(c['shared'])}" if c["shared"] else "")
                      + f")\n    {m.thoughts[c['a']]['text']}\n    {m.thoughts[c['b']]['text']}")
            print('\nAsk a model to marry them: kb thoughts marry --model NAME. Or write the child yourself: '
                  'kb thoughts marry A B --as "the new thought"')
        if not waiting and not pairs:
            print("No pair to marry yet: marriages come from thoughts in different subjects that are joined.")
        return 0

    # the rest asks a model: read, ask, marry --model
    mdl = models.load(a.models_file).get(a.model)
    g = guard()
    if a.action == "read":
        todo = tk_read.waiting(m, a.again)[: a.limit]
        if todo and inbox is None:
            raise KeyError(f"no inbox at {a.inbox}. Say where it is with --inbox PATH.")
        if not todo:
            print((arrived + "\n" if arrived else "") + "No inbox item waits to be read.")
            return 0
        chars = sum(min((s.get("chars") or mdl.budget), mdl.budget) for s in todo)
        models.gate(mdl, a.allow, chars, tk_read.sending(len(todo)))
        log, run = logged("thoughts-read", mdl.name, f"{len(todo)} inbox items")
        try:
            rows = tk_read.read_items(m, inbox, mdl, allow=a.allow, guard=g, today=today, again=a.again,
                                      limit=a.limit, lang=a.lang, run=run)
        finally:
            m.save()
            if run:
                run.end()
            if log:
                log.close()
        if a.json:
            dump(rows)
            return 0
        for r in rows:
            if r["status"] != "read":
                print(f"- {r['title']}: not read. {r.get('error', '')}")
                continue
            k = r["kept"]
            print(f"- {r['title']}: {k['thoughts']} thoughts in \"{r['subject']}\", {k['joins']} joins, "
                  f"{k['hints']} word links." + (f" {len(r['dropped'])} of the model's pieces were dropped by the check."
                                                  if r["dropped"] else "")
                  + (f" {r['checks']} hold a figure in none of their lines: marked." if r["checks"] else "")
                  + (f" {r['left_out']} lines did not fit and were not read." if r["left_out"] else "")
                  + (f" {sum(r['held'].values())} private lines stayed on this machine." if r["held"] else ""))
        left = len(tk_read.waiting(m))
        if left:
            print(f"{left} more wait. Run kb thoughts read again for the next {a.limit}.")
        return 0

    if a.action == "ask":
        log, run = logged("thoughts-ask", mdl.name, "a question")
        try:
            r = tk_ask.ask(m, " ".join(a.rest), mdl, allow=a.allow, guard=g, lang=a.lang)
            if run and r.get("asked"):
                run.record("ask", worker=mdl.name, version=r.get("model"), subject="a question",
                           tokens_in=r.get("tokens_in"), tokens_out=r.get("tokens_out"), cost=r.get("cost"),
                           duration_ms=r.get("ms"), output={"sentences": len(r["answer"]), "dropped": len(r["dropped"])},
                           scores={"traced": round(len(r["answer"]) / r["total"], 4) if r["total"] else 0.0})
        except models.ModelError as e:
            if run and models.cost_of(e):                # a paid answer that failed is still on the bill
                run.record("ask", worker=mdl.name, subject="a question", status="failed", error=str(e)[:300],
                           cost=models.cost_of(e))
            raise
        finally:
            if run:
                run.end()
            if log:
                log.close()
        if a.json:
            dump(r)
            return 0
        if not r["asked"]:
            print("The map holds no thought near that question, so no model was asked.")
        else:
            print(f"Answered by {r['worker']} ({r.get('model')}) from {r['thoughts_sent']} of your thoughts. "
                  "Check each sentence against its sources.\n")
            for i, x in enumerate(r["answer"], 1):
                print(f"{i}. {x['says']}")
                for src in x["sources"]:
                    print(f"   From: {src}")
                if x["figures_not_in_source"]:
                    print(f"   Check: {', '.join(x['figures_not_in_source'])} is in none of its thoughts.")
            if r["asked"] and not r["answer"]:
                print("No sentence passed the check, so there is no answer to show.")
            if r["dropped"]:
                print(f"\nNot shown: {len(r['dropped'])} of {r['total']} sentences cited no thought that kb sent.")
        gaps = r.get("missing", [])
        if gaps or r["missing_words"]:
            print("\n## Gaps")
            for x in gaps:
                print(f"- {x} (the model's words)")
            if r["missing_words"]:
                print(f"- Words of your question the map does not hold: {', '.join(r['missing_words'])}")
        return 0

    if a.action == "marry":
        log, run = logged("thoughts-marry", mdl.name, f"up to {a.pairs} pairs")
        try:
            r = tk_ask.propose(m, mdl, allow=a.allow, guard=g, n=a.pairs, lang=a.lang, today=today)
            if run and r["asked"]:
                run.record("marry", worker=mdl.name, version=r.get("model"), subject=f"{a.pairs} pairs",
                           tokens_in=r.get("tokens_in"), tokens_out=r.get("tokens_out"), cost=r.get("cost"),
                           duration_ms=r.get("ms"), output={"proposed": len(r["proposed"]), "passed": r["passed"]})
        except models.ModelError as e:
            if run and models.cost_of(e):
                run.record("marry", worker=mdl.name, subject=f"{a.pairs} pairs", status="failed", error=str(e)[:300],
                           cost=models.cost_of(e))
            raise
        finally:
            m.save()
            if run:
                run.end()
            if log:
                log.close()
        if a.json:
            dump(r)
            return 0
        if not r["asked"]:
            print("No pair to marry yet: marriages come from thoughts in different subjects that are joined.")
            return 0
        for x in r["proposed"]:
            print(f"- {x['id']}  {x['child']}" + "".join(f"\n    check: {n}" for n in x.get("notes", [])))
        print(f"{len(r['proposed'])} proposed, {r['passed']} pairs made nothing new. Nothing joins the map until you "
              "approve it: kb thoughts approve ID")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
