# Week 18 notes: streaming with Kafka

**What was done:** a side project in its own repository, [`live-wiki-edits`](https://github.com/HozaifaMoustafa/live-wiki-edits). It reads the edits of all Wikipedias live, sends them through Kafka and stores them in Postgres. Then we crashed it on purpose.

## The ideas
- **Batch and streaming.** Batch: collect first, work later. Our taxi pipeline runs once a month. Streaming: work on every event as it arrives.
- **Kafka.** A log that many programs can write to and read from. Reading does not remove anything.
- **Topic and partition.** A topic is a named log. It is split into partitions, so several readers can share the work.
- **Key.** Decides the partition. Events with the same key stay in order.
- **Offset.** The number of a message in its partition. Like a bookmark: it says how far a reader is.
- **Consumer group.** Readers who share the work. Every partition belongs to exactly one of them.
- **Rebalancing.** Kafka shares the partitions again when a reader comes or goes.
- **Lag.** How far a reader is behind. If it grows, the reader is too slow.

## At least once, but counted once
A reader does two things: save the data, and move the bookmark. A crash can happen between them.

| Order | After a crash |
|---|---|
| Bookmark first, then save | Edits are lost |
| Save first, then bookmark | Edits come twice |

Twice is the better problem, because we know it from Week 7: every edit has an id, and the database ignores an id it already has.

## What we measured
- Live run: 1,860 edits sent, 1,860 rows stored, although one reader was killed in the middle.
- Kafka gave the work of the killed reader to the other one after 10 seconds of silence, as configured.
- Half of the edits were in the table within 0.9 seconds.
- In the tests: 40,000 edits with a killed reader, and 3,000 with a crash exactly between save and bookmark. Both times the number was right.

## When not to use streaming
Our taxi files come once a month. Kafka would make that pipeline harder and not one second faster. Streaming is worth it when somebody acts on the data within seconds or minutes.

The 10 questions are in the PDF: [`pdf/week-18.pdf`](pdf/week-18.pdf).
