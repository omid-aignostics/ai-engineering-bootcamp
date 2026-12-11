# Breast cancer trial finder (Europe) - project outline

Status: v4 for review (2026-11-22).
More detail: [COMPETITORS.md](COMPETITORS.md) compares other tools, and
[IMPLEMENTATION.md](IMPLEMENTATION.md) explains how the app is built.

## 1. The problem

A **clinical trial** is a research study that tests a new treatment on patients. For people
with cancer, a trial can mean getting a new treatment before it is widely available. Trials
also need patients: without enough of them, new treatments take longer to reach everyone.

Yet very few patients join one. Fewer than 5 in 100 adults with cancer take part. Three
things make it hard:

- **Trials are hard to find and understand.** They are listed in official online databases
  called *registries*. Each trial has a long list of entry rules: who can join and who
  cannot. These rules are written in medical language for researchers, not for patients.
- **In Europe, the information is scattered.** Each country has its own lists, in its own
  language. There is no simple place to look.
- **The doctor is the key.** Most patients join a trial because their doctor suggests it.
  A patient who brings a short list of possible trials to the doctor makes that
  conversation much easier.

## 2. What the app does

**In one sentence:** the app helps a patient, or someone close to them, find open breast
cancer trials nearby and take a short list to the doctor.

**Who uses it:** patients with breast cancer, and the people helping them, such as a
partner, child, parent or friend. Often the person using the app is not the patient.
So the app always asks about "the patient", never about "you".

**What is in the first version:**
- Breast cancer only (more types can follow later).
- Trials in European countries.
- English only.
- Adults only (18 and over).

**What it does not do:**
- It does not decide whether the patient can join a trial. Only the trial's study team
  and the patient's doctor can decide that.
- It gives no treatment advice.
- It has no user accounts, and it does not serve drug companies.

**Why it is different from what exists today** (details in COMPETITORS.md):
- It asks a few simple questions instead of showing a complex search form.
- For every trial it shows, it explains in plain words why that trial may or may not fit,
  and shows the exact sentence from the trial's rules.
- It stores almost nothing about the patient: no name, no account, and saved searches
  are deleted automatically.
- It is independent: no drug company pays for it or for referrals.

## 3. User flow

What the user sees, step by step.

**One page.** The headline says: "Find open breast cancer trials the patient may be
able to join." Below it, all four basic questions sit together in one box, and the
trials appear underneath as soon as all four are answered. Changing any answer updates
the trials at once, so everything can be changed in one place. (Changed 2026-12-03 from
one question per screen: testing showed the answers were hard to change that way.)
"Continue a saved search" is a small section at the top of the same page.

**Step 1 - Basic questions** (all in one box):
- How old is the patient? (in age ranges, such as 50-59)
- What is the patient's sex? (men can also get breast cancer)
- Where does the patient live? (the nearest larger city from a list; Germany only in v1)
- How far could the patient travel to the trial hospital, again and again?
  The screen explains: "Many trials need regular visits, often every few weeks, for
  months. Pick a distance the patient could manage that often." Answers are travel
  times, with the distance in brackets, because relatives think in hours, not km:
  - Up to about 1 hour (about 50 km)
  - Up to about 2 hours (about 150 km)
  - Anywhere in the country
  - Also other countries
  - I'm not sure (the app uses 150 km, and the user can widen it on the results page)

  The registry does not say how often each trial needs visits, so the app cannot filter
  on it. Each trial card and the doctor PDF instead say: "Ask the study team how often
  the patient must come, and whether travel costs are paid."

The app then searches for trials that are open and looking for patients ("recruiting")
at a hospital within that distance, and says, for example: "27 open trials within about
50 km of Munich." The nearest 10 come first, with "Show more" below, and a filter for
treatment studies or observational studies.

**Step 2 - Follow-up questions.** The app now looks at the entry rules of those trials
and asks only the questions that make a difference, at most about 6. Every question has
an "I'm not sure" answer, because relatives often don't know every medical detail.
Examples:
- What type of breast cancer is it? (The type is written in the patient's pathology
  report, the lab report on the tumour.)
- Has the cancer spread to other parts of the body?
- Has the patient had chemotherapy before?
- Can the patient manage daily activities alone?

These answers are used only for this search. They are never saved.

**Step 3 - Results.** The trials are sorted into three groups:
- **"Worth asking about":** none of the answers rules the trial out.
- **"Maybe - the doctor can check":** some answers were "I'm not sure", or the trial's
  rules are unclear.
- **"Probably not a fit":** at least one answer does not match the trial's rules. This
  group is folded away by default.

Each trial shows:
- what the trial tests, in one simple sentence;
- the nearest hospital and its distance;
- whether it is still recruiting, and when the information was last updated;
- one or two reasons why it is in its group, each with the exact sentence from the trial;
- a link to the official trial page.

There are no scores or percentages. The app never says "eligible" (meaning "allowed to
join"), because only the study team can decide that.

**Step 4 - A page for the doctor.** The app makes a one-page PDF for the doctor. It lists
up to 5 trials, the main entry rules the doctor should check for each, and 3 questions
to ask, such as "Could the patient join one of these trials?"
The PDF contains no name. It is created on the spot and not kept by the app.

The user gets it in one of two ways:
- **Download:** saves the PDF, to print or attach to an email.
- **Share** (phones): opens the phone's own share menu with the PDF attached. The user
  picks their email app or a messenger and sends it to the doctor themselves. This
  button only shows where the browser supports it; elsewhere, Download is the only button.

The app never sends email itself. That way it never sees the doctor's address. The
message comes from the family, so the practice knows who it is about. The family can
add the patient's name there.

**Step 5 - Save for later (optional).** The app shows exactly what it would save: only
the basic answers from step 1. If the user agrees, the app shows a code of 4 random
words, such as `canal-candle-spoon-pebble`, only once. Words are easier to remember and
write down than letters and digits. The screen suggests writing the code down or taking
a screenshot. There is no account and no email, so a lost code cannot be recovered.

The computer picks the words at random from a fixed list of 7,277 easy English words (the
EFF password word list, minus words that would hurt or alarm a family facing cancer, such
as "casket" or "chemo"). People never choose their own code, because chosen codes are
easy to guess. 4 words give about 2.8 million billion possible codes; 3 words would be
too few (see R11). If the app is later translated into German, it gets a German list.

**Coming back.** The user opens "Continue a saved search" and types the code. Typing is forgiving:
capital letters, spaces instead of dashes, and extra spaces all work. The basic answers are
filled in automatically, and the app shows today's open trials. The follow-up questions
are asked again, because those answers were never saved. A "Delete my saved search"
button removes everything at once.

**Writing style for everything the app shows** (screens, results and the PDF):
- Short sentences: 15 words or fewer.
- Everyday words. A medical term only when the patient will see it in their own records,
  and then explained once.
- Don't name the person at all where possible: "Age", "How far is regular travel possible?",
  "Talk the list over with the care team". German: polite "Sie", never "Betroffene" or
  "erkrankte Person" (negative or stiff). German is the default language. (Changed 2026-12-11;
  was: always "the patient".)
- Never "eligible", "qualify" or a score. Instead: "may be able to join".

## 4. Requirements

"Must have" means the first version is not finished without it.

**Must have (first version, due next week)**

| # | Requirement |
|---|---|
| R1 | Find breast cancer trials that are recruiting at a hospital within the chosen travel distance |
| R2 | Ask the four basic questions together on one page; changing an answer updates the trials at once |
| R3 | Ask only follow-up questions that change the result (at most about 6), always with "I'm not sure" |
| R4 | Show results in the three groups, with 1-2 reasons per trial; every reason shows the exact sentence from the trial |
| R5 | Show for each trial: a one-sentence summary, nearest hospital and distance, recruiting status, last-updated date, link to the official page |
| R6 | Create the one-page PDF for the doctor, without keeping a copy. The user can download it, or share it from the phone's share menu. The app never sends it itself |
| R7 | Never show "eligible", "qualify" or scores. The program checks this itself; it does not rely on the AI following instructions |
| R8 | Show only real trials from the official registry. The AI cannot add trials of its own |
| R9 | Save only the basic answers, and only after the user agrees |
| R10 | Saved searches survive when the server restarts or is updated |
| R11 | Protect the code: make it 4 random words; store it scrambled with a secret key kept outside the database; never put it in a web address; limit wrong tries per internet address and also in total across the app |
| R12 | Load a saved search by its code, without retyping anything |
| R13 | Delete a saved search when asked, and automatically after 30 days without use |
| R14 | Never write health details or codes into the server's log files |
| R15 | Run on a public, secure web address (https), protected by an access key like the earlier sessions |
| R16 | Follow the writing style above on every screen and in the PDF |

**Should have:** when no trial is found, point to the doctor and to a national cancer help
line. Test the app with 20-30 made-up patients.

**Later:** German language, "new trials since your last visit", more cancer types, a chat
to ask questions about one trial, and the EU's own trial database as a second source.

## 5. Session 4 deliverables

The bootcamp's Session 4 asks for memory that lasts between visits. How this app meets
each point:

| Deliverable | How |
|---|---|
| Extend the capstone | Builds on the app from Sessions 1-3 (web API, Claude with checked answers, access key, hosting, Streamlit screens) |
| Durable memory store | Saved searches live in a database (Render Postgres, Frankfurt), not in the server's memory |
| Cross-session recall | Save a search in visit A, restart the server, enter the code in visit B: the search comes back without retyping |
| Critical rules in a file the AI always reads | The rules go into Claude's instructions inside the app, and into CLAUDE.md, a file the coding assistant reads at the start of every session |
| Public HTTPS URL | Hosted on Render |
| Streamlit demo | Screenshot or short video: save, restart, come back with the code |
| README paragraph | What we store, when we save it, where it lives, how we find it again, when we delete it |

## 6. Known risks (accepted for the demo, which uses made-up patients only)

- **Medical device rules.** EU law (the MDR) treats some health software as a medical
  device, with strict approval. Software that sorts trials by how well a patient fits
  may come close to that line. Before real patients use the app: get expert advice, or
  remove the groups and only explain the rules.
- **Data leaving the EU.** To write plain-language summaries, the app sends trial texts
  to Claude (Anthropic, USA). The plan keeps the patient's answers out of these requests.
  A real product would still need a formal data agreement or EU hosting.
- **Privacy law.** Even without a name, a saved search about cancer counts as health data
  under EU privacy law (GDPR). So the app asks before saving, saves as little as possible,
  and deletes automatically.

## 7. Open questions

1. Some European trials are only in the EU's own database, not in the one we use. How
   many? (Check by hand: pick 20 trials from the EU database and see if we have them.)
2. Can someone with medical knowledge check our test answers for the made-up patients?
3. Should a saved search also remember which trials were shown last time, so the app can
   say "3 new trials since your last visit"? (For now: no.)
