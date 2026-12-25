# Study notes as PDF

Phone-sized study notes in the Desert Night identity. Every week gets one.

1. Copy the newest file in `pages/` to `pages/week-NN.html` and replace the text.
2. On the cover, set `data-built` to the number of finished weeks: that many stars light up.
3. Run `python docs/notes/pdf/build.py week-NN`, then check every page.

**Each week's pages:** cover, how the data moves (only if it changed), the ideas in simple words, what we found, 10 questions, what comes next.

**Rules:** 456 x 808 px pages; night pages (`class="p n"`) for the cover, questions and last page, light pages for reading; feather blue is the only accent; no small label above a heading; every number comes from the project.

The marks, colours and type come from the `brand/` folder of the portfolio repository, which stays the source of truth. Font licences are beside the fonts.
