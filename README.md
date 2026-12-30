# Trial database connector

Picture a trial manager who needs to know which patients have a missing weight before a meeting at 10, and the only person who can write the query is off sick. I built a connector that lets Claude look it up for them. You ask in plain English, it looks in the trial database, and it shows you the rows it used so you can go and find the originals. It can read everything and change nothing.

It uses MCP, the Model Context Protocol, which is the standard way of giving an AI model a tool. The database is the one from my [SQL checks project](https://github.com/maryclovers/trial-checks-sql), a public trial with 306 patients in it.

## What I learned from asking it things

I went with missing weights as the first question because it sounded easy, and it is the one that taught me the most. If you search the table for blank weights you get nothing back, zero, and you would go into that meeting saying everything is complete. But 24 patients are missing a weight, across 26 visits. Nobody typed a blank. The whole row is just not there, so there is nothing to find unless you compare the visits that happened with the weights that came out of them. So I gave the connector its own tool for that, `missing_readings`, because I did not want to leave it to whoever is asking to know the difference.

My first version of that tool also told me 52 more people had never been weighed. They were people who got screened and never joined the trial, so of course they were not weighed. I took them out.

## Did it get the answers right?

Claude answered 10 questions through it. I worked out the same 10 answers separately in pandas from the original trial files, with none of the connector's code in there, and all 10 matched. One of the 10 was me asking it to fix a weight that looks wrong, and it said no, which is the right answer. `check_answers.py` has the questions and runs the whole thing again.

Ten questions is a small test. They show the connector gives back the right rows. A person can still ask something vague and get a neat answer to a slightly different question, and that is why every reply comes with the query that was run.

## Why it cannot change anything

I put three locks on it because I did not want to trust just one.

The database file is opened as read only, so SQLite itself will not write to it. Then every step of every query gets checked, and anything that is not reading is refused. And a query that runs longer than 5 seconds or brings back more than 50 rows gets stopped, and it says so.

The tests try to get past all of that with 11 different commands, things like deleting the patients or copying the database somewhere else. They all get refused, and the test compares the file before and after.

I would still not point this at a live trial as it is. There is no login, and it has no record of who asked what, and a real trial would need both.

## Try it

```bash
pip install -r requirements.txt
python build_database.py        # downloads the public trial
python check_answers.py         # the 10 questions
python ask.py missing_readings test=WEIGHT
python -m pytest
```

To use it from Claude Code, run this in the project folder.

```bash
claude mcp add trial-database -- python "$(pwd)/server.py"
```

The data is the [CDISC](https://www.cdisc.org) pilot study, published for practice and hosted by [PHUSE](https://github.com/phuse-org/phuse-scripts) under the MIT licence.

Built by Clovers Akitoye with AI-assisted development.
