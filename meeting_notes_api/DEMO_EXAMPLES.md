# Demo examples

Six meeting notes to paste into the page at http://localhost:8001/, from easy to hard. Under each one is what a good answer looks like, so you can say whether the model got it right.

Tip: run one example before you present. The first call after a break is slow because the model has to load.

## 1. One clear task (easy)

```text
Ahmar will fix the login bug by Friday.
```

Good answer:

| Title | Assignee | Due |
|---|---|---|
| Fix the login bug | Ahmar | Friday |

Shows: the basic job.

## 2. Casual chat style (easy)

```text
ok hina can u send the invoice to the client tmrw. and bilal pls update the readme whenever
```

Good answer:

| Title | Assignee | Due |
|---|---|---|
| Send the invoice to the client | Hina | tmrw |
| Update the readme | Bilal | *(blank)* |

Shows: messy writing still works, and "whenever" is not a deadline.

## 3. Nothing to do (easy)

```text
We talked about lunch options and the weather. Everyone agreed the new coffee machine is great. Nothing to action.
```

Good answer: no tasks at all (an empty table).

Shows: the model must not invent work when there is none.

## 4. Missing owner, missing date (medium)

```text
Quick standup. Someone needs to renew the domain before the end of the month. Sara will review the pull request. Maybe Ahmar can look at the slow dashboard if he has time. Bilal will call the vendor on Monday.
```

Good answer:

| Title | Assignee | Due |
|---|---|---|
| Renew the domain | *(blank)* | end of the month |
| Review the pull request | Sara | *(blank)* |
| Call the vendor | Bilal | Monday |

The dashboard item is a "maybe", so either leave it out or accept it with no date.

Shows: `null` for anything the notes don't say, and the model not guessing names.

## 5. A normal meeting (medium)

```text
Weekly product sync, Tuesday

Attendees: Sara, Bilal, Ahmar, Hina

Sara said the checkout page is still loading slowly on mobile. Bilal will profile the API calls behind it and share findings by Friday. Ahmar thinks the image sizes are part of the problem, so he'll compress the product images before the next release.

The client asked for a CSV export of the monthly report. Hina will draft the requirements and send them to the client by March 12. We agreed this is a priority over the dashboard redesign.

The SSL certificate expires on March 20 and nobody has renewed it yet. Someone needs to take care of that.

Sara will book a demo slot with the client for the week of March 24. Bilal mentioned he might look into adding rate limiting to the public API if there's time, but nothing is committed.

Next sync is the same time next Tuesday.
```

Good answer:

| Title | Assignee | Due |
|---|---|---|
| Profile the API calls behind the checkout page | Bilal | Friday |
| Compress the product images | Ahmar | before the next release |
| Draft the CSV export requirements and send them to the client | Hina | March 12 |
| Renew the SSL certificate | *(blank)* | March 20 (or blank) |
| Book a demo slot with the client | Sara | week of March 24 |

Bilal's rate limiting is not committed, so it should be left out.

Shows: picking real tasks out of a long text, and ignoring the chatter.

## 6. Changes of mind (hard)

```text
Product review, Thursday. Hina said she would finish the pricing page copy by Monday, but she is swamped with the launch, so Ahmar will take over the pricing page copy instead. The deadline stays Monday. We decided to postpone the mobile app release to April, no action needed. Bilal said the payment bug was fixed last week, so nothing to do there. Everyone should send their timesheets to Sara by end of day Friday. Sara will also set up the retro meeting, but only if the launch goes well.
```

Good answer:

| Title | Assignee | Due |
|---|---|---|
| Finish the pricing page copy | Ahmar | Monday |
| Send timesheets to Sara | Everyone (or blank) | Friday |

The retro meeting is conditional, so it can be left out or included with no date. These should **not** appear: a task for Hina (it was reassigned), the mobile release, and the payment bug.

Shows: the hardest case for a small model. It has to follow who ends up with the task, and ignore decisions and finished work.

## What to say about the results

The format is always valid. The content is where a small model slips, such as a missed due date or a task that was reassigned. That's expected, and it's what the Week 4 labs measured.
