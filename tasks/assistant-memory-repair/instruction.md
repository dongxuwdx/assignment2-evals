# Fix the assistant's memory store

`/app/memstore` is the memory store of an internal employee assistant. It ingests
event files and answers questions such as "what is this employee's ID?" or "how
much have they claimed for travel?". Users report that it sometimes answers with
outdated or wrong values.

Make the store satisfy every rule in `/app/SPEC.md`. `/app/README.md` describes
some of the reported symptoms. Those reports are examples only; the specification
is the complete list of requirements, and your work is checked against it with
other event files.

The current version is already running, and its state directories must keep
working after your change. `/app/SPEC.md` describes how to read them.

Keep the command-line interface described in the specification. You may change or
replace any code inside `/app/memstore`. Use only the Python standard library.
