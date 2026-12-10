# Day 2 investigation map native regression
Regular title playthrough from Day 1 generates the Chapter Day 2 save. No game state was injected. Arima room, Hell Gate and Ito room are reached from the real Day 2 map. The optional Arima click, partial Hell Gate search, and Ito rewind are followed by real map exits.
- map-before: reproduces the inaccurate Ito rewind text on the regular route.
- map-fixed: the initial text-only fix still exposed a failed assertion after reloading within the rewind.
- map-cold: the first save fix restored the active rewind frame but still exposed lost visit history after a fresh process.
- final-map and final-cold: 19 asserted conditions passed. After rewind reload, the selected frame and recorded visit order survive. Main story remains reachable. Existing clues retain exactly one notebook entry and early exit from Hell Gate preserves required clues.
- Source files promoted byte-for-byte from the verified stage after checking the diff. Temporary saves were isolated.
