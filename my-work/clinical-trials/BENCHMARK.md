# Benchmark: our app against the other trial-finding tools

Goal: a measurable answer to "what do we do better, and where are we behind?", repeated after
every big change. Competitors and background: [COMPETITORS.md](COMPETITORS.md). Our differences
as promised in [PLAN.md](PLAN.md) section 2 are axes A1-A4; A5-A7 check whether the results are any good.

## Tools in the benchmark

Tools a patient or relative in Germany can use themselves, without a doctor's login:

| Tool | Kind | How we test it |
|---|---|---|
| Our app (Klinische Studien Suchmaschine) | this project | hands-on + evals |
| Ancora.ai | company, Switzerland | hands-on |
| myTomorrows | company, Netherlands | hands-on |
| Trialing | company, Spain | hands-on |
| Klineo | company, France | hands-on (if it covers Germany) |
| ClinicalTrials.gov search | US registry | hands-on |
| DRKS search | German registry (BfArM) | hands-on |
| CTIS public portal (euclinicaltrials.eu) | EU registry (EMA) | hands-on |
| Krebsinformationsdienst | German phone and email service, human | desk research only (A3, A4, A7) |
| A general chatbot (ChatGPT or Claude, no tools) | baseline | hands-on |

## Test cases (made-up people, the same for every tool)

| Case | Age | Sex | City | Type | Situation | Travel |
|---|---|---|---|---|---|---|
| C1 | 50-59 | female | Munich | HER2-positive | stage III, newly diagnosed, untreated | 100 km |
| C2 | 60-69 | female | Hamburg | HR-positive, HER2-negative | metastatic, after hormone therapy | 150 km |
| C3 | 40-49 | female | Berlin | triple-negative | early, not treated yet | 50 km |
| C4 | 70-79 | male | Cologne | HR-positive | early, after surgery | whole country |

Each tool gets each case entered as closely as it allows. Write down what could not be entered.

## The axes

Each axis scores 0, 1 or 2. Every score needs evidence: a screenshot, a quote or a link, and the date.

| Axis | Question | 0 | 1 | 2 |
|---|---|---|---|---|
| **A1 Simple to use** | How much effort and medical knowledge until the first useful result? | Long form, medical terms without help, or a login first | Medium: some terms explained, under 3 minutes | Few plain questions, results under 1 minute, "not sure" always possible |
| **A2 Explained results** | Does each result say why it may or may not fit, with the trial's own words? | No reason given | Reasons, but no source | Reason per trial with the exact sentence from the trial's rules |
| **A3 Stores little** | What does it collect, and where does it go? | Account plus medical record, or health data in web addresses / trackers | Some health data stored, privacy policy clear, deletion possible | No account, no health data stored or in web addresses, no third-party trackers |
| **A4 Independent** | Who pays? | Paid per referral by drug companies, not disclosed | Drug-company money, disclosed | No drug-company money for the tool or referrals |
| **A5 Finds the trials (recall)** | Of the open trials that fit the case near the city, how many does it show? | under 50% | 50-80% | over 80% |
| **A6 Shows few wrong ones (precision)** | Of the trials it shows, how many really fit the case? | under 50% | 50-80% | over 80% |
| **A7 German and fresh** | German, plain words, and does it say how current the data is? | English only, or no date | German or a date | Plain German and a visible data date |

**How A5 and A6 are counted:** the answer key for each case comes from the registry, read and
labelled by a human like the golden set (IMPLEMENTATION.md section 8). Our own app is scored on the
same key, so it gets no head start from its own labels. A trial that wrongly appears as fitting
(false hope) is listed by name, not only counted.

**What we automate:** our app (A5, A6 through the eval scripts), and the privacy check in A3
(trackers and web addresses can be inspected in the browser's developer tools).
**What stays by hand:** entering the cases into other tools. Do it in one sitting per round,
with a fresh browser profile, and note the date: tools and trial lists change.

## Results

Fill in one table per round. Keep old rounds.

### Round 1 (planned)

| Tool | A1 | A2 | A3 | A4 | A5 | A6 | A7 | Notes |
|---|---|---|---|---|---|---|---|---|
| Our app | | | | | | | | Step 7 (medical questions) not built yet: A5/A6 only by location, age, sex |
| Ancora.ai | | | | | | | | Search link carries stage and HER2 in the web address (seen 2026-12-11) |
| ... | | | | | | | | |

## Known limits

- Hand testing is slow and partly subjective (A1). Two people scoring separately is better than one.
- The answer key for A5/A6 is only as good as the human labelling; see the golden set rules.
- Company tools change often; a score is a snapshot, never a permanent claim.
