# Week 6 notes: APIs with Python

**What was done:** a script that downloads one month of hourly New York weather and saves the raw JSON. September 2026: 720 hours, 163 of them with rain, 196.5 mm in total, 10.5 to 30.2 °C.
**File:** `src/extract_weather.py`

## The ideas
- **API request.** A URL plus parameters (place, dates, variables). The answer is JSON plus a status code.
- **Status codes.** 200 worked; 4xx means your request is wrong; 5xx means their server has a problem; 429 means slow down.
- **Timeout.** Without one, a script can wait forever for a server that never answers.
- **Retry with backoff.** Wait about 1, 2, 4, then 8 seconds between tries. The small random part (jitter) stops many clients from retrying at the same moment.
- **Retry only what can recover.** A timeout, 429 or 5xx may work next time. A 400 never will.
- **Completeness check.** A 200 does not mean the data is all there. The script counts the hours and stops if any value is missing.
- **Store times in UTC.** Convert to local time only when you use them.

## The bug worth remembering
We asked for September with `timezone=America/New_York`. The API answered with `GMT-5`, New York's winter offset, because the request was made in December. September is `GMT-4`.

Comparing with the UTC data showed that all 720 hours were one hour off. There was no error and the numbers looked normal. Rain at 17:00 would have been joined to the taxi trips of 16:00.

**Fix:** request UTC and convert with Python's `zoneinfo`, which knows when the clocks change. That is also why March has 743 hours and November has 721.

## Three pieces of code to understand
1. `is_temporary`: decides which errors are worth retrying.
2. `month_range_utc`: turns a New York month into a start and end in UTC.
3. `check_complete`: proves the month is whole before the file is saved.

## Check yourself
1. Why retry a 503 but not a 400?
2. What does jitter prevent?
3. Why does March have 743 hours in New York?
4. Why was the timezone bug hard to see?
5. Why save the raw JSON instead of a cleaned table?

<details><summary>Answers</summary>

1. A 503 is the server's temporary problem. A 400 means the request is wrong and will fail every time.
2. Many clients retrying together and overloading the server again.
3. The clocks go forward one hour in March, so one hour does not exist.
4. Nothing failed: 720 rows, sensible values, status 200. Only comparing with a second source showed it.
5. If the cleaning rules change, you can rebuild from the raw file without calling the API again.
</details>
