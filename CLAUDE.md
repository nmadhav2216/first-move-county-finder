# Housing data project (FDA I)

Question: where in the United States is a home still affordable on a finance
salary, and what does it cost to live there?

Rules for every task in this folder:

- Save every downloaded file under data_raw/ exactly as the server sent it,
  with the date of the pull in the file name, and never edit a raw file.
- Keep data_raw/manifest.csv with one row per file: file name, URL, time of
  the pull, size in bytes, SHA-256 hash, and row count.
- After every pull, report the number of rows and columns, then a short
  table with one line per column: its name, its type in plain words (text,
  whole number, decimal, date), and one example value. Do not print rows
  unless I ask for them.
- Compute every number by running code, never from memory. Answer in plain
  sentences, and do not paste code into your reply.
- Identifier columns (FIPS codes, zip codes, account numbers) are text. Keep
  their leading zeros.
- If something I ask for is missing or unclear, ask before guessing. Do not
  invent files, columns, or URLs.

## Inspection checklist

When I give you a data file, run these ten checks and report the results
in this order, as short tables or sentences and never as printed rows.
Do not skip a check because it looks unnecessary:

1. Rows and columns.
2. Unit of observation: say in one sentence what one row represents, and
   ask me if the file does not make it clear.
3. The key column: which column identifies a row, its type, whether its
   values are unique, and whether codes kept their leading zeros.
4. A table with one line per column: its name, its type in plain words
   (text, whole number, decimal, date), and one example value. Say which
   date-like columns are stored as text.
5. Period covered: the first and last date, and whether any period is
   skipped.
6. Missing values by column, as a count and a share of rows.
7. Exact duplicate rows, and duplicate values of the key.
8. For each numeric column: minimum, median, mean, maximum.
9. For each text column with fewer than 60 distinct values: the counts of
   each value.
10. Shape: wide (one column per period) or long (one row per unit and
    period).

Then write a half-page data memo to output/memo_<file>.md with these
headings: Source and pull date; Rows and unit of observation; Period;
Missing and duplicates; Caveats. Every number in the memo must come from
the checks you just ran.
