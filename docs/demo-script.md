# Demo video: 3 minutes

**Before you record:** open these tabs in this order: the dashboard, the architecture picture, the test `test_one_broken_record_stops_at_the_gate` in `tests/test_dbt.py`, the README. Phone or laptop both work. Speak slowly; a small mistake is fine, just go on.

| Time | Show | Say |
|---|---|---|
| 0:00 | Dashboard, top | "Does rain change how New York takes taxis? I took a year of data to find out: 43.6 million rides." |
| 0:15 | The two ranges | "In the rain, probably four percent more rides. In snow, probably eighteen percent fewer. The line shows where the truth could be. It touches 'no change', so I say *probably*." |
| 0:40 | Rides per day, touch 23 February | "Here is one day. About 22 centimetres of snow in two days, and only 22 thousand rides instead of 119 thousand." |
| 0:55 | Choose Queens, then a month | "I can look at one borough or one month." |
| 1:05 | Architecture | "This is how it works. The files come once a month. Airflow downloads them, cleans them, checks them and builds the tables with dbt. The same project runs on my computer with Postgres and in the cloud with Databricks. The results are identical." |
| 1:40 | The blue "Checks" box | "This part is important to me. I added one fake trip on purpose. The check saw it, but the bad trip still got into the final table. So now the checks are a gate: if one fails, nothing after it runs." |
| 2:05 | The test in the code | "And this test makes sure that it stays that way." |
| 2:15 | README, "in an interview" | "My favourite discovery: 194 thousand rides were in the data twice. A search for exact copies found nothing, because the two records were not exactly equal." |
| 2:40 | Dashboard, "Why one month is not enough" | "After two months I had ten percent. After a year, four. More data made my answer smaller, and more honest." |
| 2:55 | README, top | "The code, the notes and the mistakes are on GitHub. Thanks for watching." |

**After recording:** upload it (YouTube "unlisted" or Loom is enough) and put the link in the README under the dashboard link.

**If somebody asks more:** the five findings in the README each link to a page that explains them. Practise saying each one in two sentences.
