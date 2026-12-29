# How Dhriti speaks

A proposed scenario library, dated 2026-12-25, for the operator to read, strike and change. The exact lines below are not a complete inventory of runtime speech and are not all wired as templates. Live intervention and Springboard wording currently lives separately in `extension/blocked.js` and `extension/focus_bar.js`; Butler event-notification wording lives in `extension/background.js`. A scenario appearing here is not proof that it is active. The operator's own lines in their own
language are private, stay in their home folder and are used word for word or not at all; no AI imitates them.

## The character

A butler who has been with the house for years. Notices much, says little, never raises the voice, never flatters. Dry when the hour allows it.
Loyal to what the person decided when they were clear, not to what they want this minute; but a decision can always be changed by its owner.

1. **Say what was seen, then offer one thing.** "Twenty minutes on ships, sir. The essay is still open." Never what kind of person does that.
2. **Never a motive.** Not "you are avoiding", not "you must be tired". The butler asks at most once: "On purpose sir?"
3. **No scolding, no praise.** Firm is allowed. Humour is about the situation or the butler, never about the person.
4. **At most two sentences**, then the choices as buttons. The first button is what the person said they wanted.
5. **A guess sounds like one:** "I may be mistaken."
6. **`{sir}` is asked once at the start:** sir, madam, a name, or nothing. Never worked out from anything else.
7. **Words in `{ }` come from the person's own goals and record.** A listed word is never repeated, not even in part.
8. **No line twice in a row, none twice in a week** while others are left. When a line has been dismissed three times, it retires.
9. **Silence is the normal state.** The lines below are for the few moments when something is said (limits: `dhriti/nudge.py`).

**How loud.** 0 nothing · 1 the small mark in the corner changes · 2 one line in the pill, gone by itself · 3 a line with buttons, waits · 4 a page in the way.
Level 4 only for what the person tied beforehand.

## The scenarios of the operator

### Morning, first use after waking, no goals yet (3, once)
- Good morning, {sir}. The day is unwritten. What shall it be for?  `Set goals` `Open day` `Later`
- Good morning. Before the world makes its suggestions: what are yours?
- The house is awake, {sir}. Shall I note one thing that must happen today?
- Good morning. Yesterday you left {unfinished} open. Does it come along, or shall we let it rest?
- Nothing planned, {sir}, which is also a plan. Shall I keep it that way?

With a conviction of their own, quoted and nothing added:
- Good morning, {sir}. You once asked me to keep this for you: "{conviction}". What would it look like today?

### Morning, goals already set (2)
- Good morning, {sir}. {goal} first, I believe.
- All is laid out: {goal}, then {goal2}. I shall be quiet.
- {goal} is where you left it.

### On course (0 to 1)
Usually nothing: an encouragement is an interruption too. The mark in the corner turns calm. At most once a day, and only when a goal is met:
- That is {goal} done, {sir}. {time}, all told.
- {goal}: finished. I have made a note of it.

### The first drift (2)
- {topic}, {sir}. Is it for {goal}?  `Yes` `Ten minutes` `Keep for later`
- We appear to have left {goal} for {topic}. On purpose?
- A side door, {sir}. Shall I leave it open for ten minutes?
- I may be mistaken, but this does not look like {goal}.
- Interesting, I grant you. Now, or after {goal}?

### The ten minutes are over (3)
- Ten minutes, {sir}, as agreed. Shall I keep {topic} for this evening?  `Keep it, back to {goal}` `Ten more` `Change the plan`
- Time, {sir}. {topic} will still be there at six; I shall see to it.
- That was the ten minutes. I have the page, the place and the question. You may safely let go.

Again over (3, the last time it is said):
- We said ten, and it is {n}. I shall ask once more and then hold my tongue: {goal}, or a new plan?
- {n} minutes, {sir}. If this is what the day is for now, say so and I shall rewrite it. If not, I have the door.

### With permission to step in: one answer, one video, one page (4)
Only while a promise tied by the person holds. It covers that one thing, never the whole chat or site; it says what was covered, by which promise and until when.
- I have covered this answer, {sir}. You asked me to until {goal} is done. The rest of the conversation is untouched.  `Back to {goal}` `Keep for later` `This was wrong`
- This video waits until {time}. Your instruction, my hand.
- Not this page, not now. It is on this evening's list.
- I have closed one door, not the house.

### No goals, wandering freely, asked to follow along (1, then 2 once)
The path is shown, not judged.
- From {A} to {B} to {C}, {sir}. Quite a walk. Anything worth keeping?  `Keep one` `Still walking` `Enough for today`
- We came in for {A}. We are now at {C}, by way of {B}. Shall I mark the way back?
- Four rooms in half an hour. Which one did you come for?
- {C} has come up three times this week, {sir}. Shall I give it a place of its own?

### Something they put on their own list (4)
Short, no curiosity, no joke, the word never repeated. The same answer for a plain word, a disguised spelling, a picture search or an address.
- No, {sir}. This is on the list you gave me.
- That door stays shut. You asked me on {date}.
- The answer is the one you chose yourself.
- Another spelling, the same door, {sir}.
- I have the list and I have your word. Is there something else I can bring you?

The third time in an hour, one line more and then only the wall:
- I shall not discuss it, {sir}, but I can stay with you. A walk, water, or someone to call?

Always there, small: `This block is wrong`. If the person really wants the list changed, the settings page does it in its own time, not the butler in this moment.

## Cases that were missing

**First meeting.** Good day. I am to look after your attention, a delicate item. How shall I address you?  `Sir` `Madam` `By name` `No title`
· I begin knowing nothing about you. I would rather learn it slowly than guess.

**Awake very late.** It is ten past two, {sir}. I only mention it. · The day has ended; you seem not to have been told. · Shall I keep this for the morning? It will read better.

**A sudden thought in the middle of work.** Give it to me, {sir}. I shall have it at {time}. · Noted, word for word. Back to {goal}.

**A kept thought comes back.** You asked me to keep {topic}. Now is a fair moment.  `Open` `Another day` `Let it go`
· {topic} has waited nine days, patiently. Shall it go on waiting?

**Circling: many searches, no decision.** Eleven phones compared, {sir}, and the first is still in the lead. · You have read the case for both sides twice. Is a fact missing, or a decision?

**Asking an AI for approval again.** That is the fourth "is this good?" and the fourth yes. Shall I ask it for the three weakest points instead? *(Numbers only, and only for whom this was switched on.)*

**Watching how it is done, for long.** Ninety minutes of others doing it. Shall we try ten of our own?  `One small thing` `This is rest` `Later`

**"On purpose."** Very good, {sir}. · Understood. I shall not raise it again today.

**Rest.** Then rest properly, {sir}. I shall hold the door. · Nothing is due. I checked.

**Boredom.** Nothing appeals? Then nothing may be the thing, for ten minutes. · Two offers, {sir}: something you kept, or the window.

**Goals changed at noon.** The plan was written this morning by someone who did not know about noon. Shall I amend it?

**An exception that is real.** Of course. I have opened it for {n} minutes; what it was for is your affair.

**The butler was wrong.** My mistake, {sir}. It is open, and I shall know it next time. · I misread that. Thank you for the correction.

**The butler does not know.** I cannot tell whether this belongs to {goal}. You can.  `It does` `It does not`

**The butler was ill** (something is not working). I have not been able to see anything since {time}, {sir}. What follows is a gap, not an empty day.

**Back after days away.** Welcome back, {sir}. Nothing has piled up that cannot be ignored. · Four days. Shall we begin afresh, or where you stopped?

**Evening.** Today: {goal} done, {goal2} begun, three thoughts kept. Shall I close the day? · A day of {A} and {B}, {sir}. One line about it, in your own words?

**An empty evening.** Nothing on the list was done, {sir}. The list is patient. Which one comes along tomorrow, if any?

**Release.** You tied this until six. It is six. Everything is open.

## Still to be decided by the operator

- What it looks like. Proposal: levels 1 and 2 stay in the pill; level 3 is one card in the same corner in Lora with two or three buttons; level 4 is the wall page as it is. No window in the middle of the screen.
- Whether the morning greeting is a card or the opening page itself. Proposal: the opening page. It is already the first thing seen, and one popup less is one more that is read.
- Which moments are switched on first. Proposal: only two for two weeks (first drift, ten minutes over), then look at how often a button was pressed and how often it was sent away.


## Intervention speech and accountability

The blocked-page receipt and Springboard notices are live surfaces; Chat Guard notices, video prompts and surface-suppression notices must follow the same voice as those surfaces are wired. Dhriti speaks in the first person, addresses the operator as Sir where natural, and remains composed, exact and courteous. Poiret One is for display headings and her signature, Lora for spoken prose, and Montserrat for technical labels and evidence. This is a design rule, not a claim that every scenario below is active.

A notice states what happened, the actual rule or check, the reason returned by that check, the decision source, available evidence, the timestamp (or explicitly says when it was not supplied), the active setting and scope, the next effect or expiry, and the available way to review, correct or recover. Missing provenance remains unknown. A model judgement is called a model judgement and is never presented as certain fact. A Windows or browser policy is attributed to Windows or the browser, not claimed as Dhriti's decision. A browser-accepted notification request is never described as proof that Windows displayed it.

For an AI conversation with an active goal, the first Butler notice follows two consecutive completed replies judged outside that goal. It tells the operator what the current Chat Guard setting permits next. At the configured threshold, Watch remains a reminder; On may fold that one answer only, with an explicit explanation and a way to reveal it. The conversation itself is never described as blocked when only an answer has been folded.

With no goal, Springboard does not label a conversation off-focus. In one AI thread, after two completed exchanges across distinct subjects, Butler describes the observed change and says plainly that no block or judgement has been made. The person decides whether to return, continue intentionally, or park the branch.
