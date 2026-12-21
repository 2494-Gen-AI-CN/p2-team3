/* glossary.js — centralized technical-terminology glossary for every notes page.
 *
 * ONE source of truth (GLOSSARY below). At load time this script:
 *   1. scans the page prose (.reading-col) for any glossary term that appears,
 *   2. underlines each occurrence and attaches a hover tooltip,
 *   3. builds a "Key terms" block in the left rail listing only the terms
 *      present on THIS page — click opens a popup with the definitions.
 *
 * Definitions are deliberately short: one plain-language sentence.
 * The harness Wire step APPENDS new entries from each day's research brief
 * between the GLOSSARY:BEGIN / GLOSSARY:END markers. Keep entries unique
 * (case-insensitive across term + aka); tests/test_glossary.py enforces it.
 *
 * Entry shape: { term: display form, def: one sentence, aka?: [alt surface forms] }
 * Simple trailing-"s" plurals are matched automatically; add irregulars to aka.
 */
(function () {
  "use strict";

  // ---- THE GLOSSARY (single source of truth) --------------------------------
  var GLOSSARY = [
    // GLOSSARY:BEGIN
    // — programming fundamentals —
    { term: "interpreter", def: "A program that runs your code line by line without producing a separate compiled file." },
    { term: "compiler", def: "A program that translates your whole source code into machine code before it runs." },
    { term: "REPL", def: "Read-Eval-Print Loop — an interactive prompt where you type one expression at a time and see the result.", aka: ["read-eval-print loop"] },
    { term: "variable", def: "A named slot that holds a value you can read and change.", aka: ["variables"] },
    { term: "function", def: "A named, reusable block of code that takes inputs and returns a result.", aka: ["functions"] },
    { term: "class", def: "A blueprint that defines the data and behaviour shared by objects of one kind.", aka: ["classes"] },
    { term: "object", def: "A single instance built from a class, with its own data.", aka: ["objects", "instance", "instances"] },
    { term: "inheritance", def: "A class reusing and extending the behaviour of a parent class.", aka: ["inherit", "inherits", "subclass", "subclasses"] },
    { term: "module", def: "A single Python file whose functions and classes you can import elsewhere.", aka: ["modules"] },
    { term: "package", def: "A folder of related modules that import as one unit.", aka: ["packages"] },
    { term: "virtual environment", def: "An isolated folder of installed packages so one project cannot break another.", aka: ["venv", "virtualenv"] },
    { term: "exception", def: "An error object raised when something goes wrong, which you can catch and handle.", aka: ["exceptions"] },
    { term: "iterator", def: "An object that hands you items one at a time until none are left.", aka: ["iterators", "iterable", "iterables"] },
    { term: "unit test", def: "A small automated check that one piece of code does what it should.", aka: ["unit tests", "unit testing"] },
    { term: "JSON", def: "A plain-text format for structured data that almost every language and API can read." },
    { term: "API", def: "Application Programming Interface — the set of calls one program exposes so other programs can use it.", aka: ["APIs"] },

    // — version control —
    { term: "version control", def: "Tracking every change to a codebase so you can review, undo and collaborate.", aka: ["source control"] },
    { term: "commit", def: "A saved snapshot of your changes with a message describing them.", aka: ["commits"] },
    { term: "branch", def: "A separate line of work in a repository that can later be merged back.", aka: ["branches"] },
    { term: "merge", def: "Combining the changes from one branch into another.", aka: ["merges", "merging"] },
    { term: "pull request", def: "A request to merge your branch, where teammates review the changes first.", aka: ["pull requests", "PR", "PRs"] },

    // — data & SQL —
    { term: "schema", def: "A defined shape for data — which tables, fields and types exist.", aka: ["schemas"] },
    { term: "primary key", def: "The column that uniquely identifies each row in a table.", aka: ["primary keys"] },
    { term: "foreign key", def: "A column that points to the primary key of another table to link rows.", aka: ["foreign keys"] },
    { term: "join", def: "Combining rows from two tables based on a matching column.", aka: ["joins"] },
    { term: "transaction", def: "A group of database operations that either all succeed or all roll back.", aka: ["transactions"] },
    { term: "ACID", def: "Atomicity, Consistency, Isolation, Durability — the guarantees a reliable database transaction gives." },
    { term: "normalization", def: "Organising tables so each fact is stored once, reducing duplication and update errors.", aka: ["normalize", "normalized"] },
    { term: "ETL", def: "Extract, Transform, Load — pulling data from sources, reshaping it, and loading it into a store.", aka: ["ELT"] },
    { term: "data warehouse", def: "A database optimised for analysis across large volumes of historical data.", aka: ["data warehouses", "warehouse"] },
    { term: "OLTP", def: "Online Transaction Processing — databases tuned for many small, fast reads and writes." },
    { term: "OLAP", def: "Online Analytical Processing — databases tuned for big aggregate queries over history." },

    // — machine learning —
    { term: "model", def: "A function learned from data that maps inputs to predictions.", aka: ["models"] },
    { term: "training", def: "Adjusting a model's internal numbers so its predictions match known examples.", aka: ["train", "trained"] },
    { term: "inference", def: "Running a trained model to get an answer, as opposed to training it." },
    { term: "feature", def: "One measurable input a model uses to make a prediction.", aka: ["features"] },
    { term: "label", def: "The known correct answer for a training example.", aka: ["labels"] },
    { term: "overfitting", def: "When a model memorises its training data and performs badly on new data.", aka: ["overfit", "overfits"] },
    { term: "tensor", def: "A multi-dimensional array of numbers — the basic data structure in deep learning.", aka: ["tensors"] },
    { term: "neural network", def: "A model built from layers of simple units whose connections are tuned during training.", aka: ["neural networks", "neural net"] },
    { term: "epoch", def: "One full pass through the training data.", aka: ["epochs"] },

    // — generative AI —
    { term: "LLM", def: "Large Language Model — an AI trained on huge amounts of text to predict and generate language.", aka: ["LLMs", "large language model", "large language models"] },
    { term: "token", def: "A chunk of text (roughly a word-piece) that a model reads and counts one at a time.", aka: ["tokens"] },
    { term: "context window", def: "The fixed amount of text a model can hold in view at once — its working memory.", aka: ["context windows"] },
    { term: "prompt", def: "The text instructions and context you give a model to steer its answer.", aka: ["prompts"] },
    { term: "hallucination", def: "When a model states something fluent and confident that is simply false.", aka: ["hallucinations", "hallucinate"] },
    { term: "embedding", def: "A list of numbers that captures a text's meaning so similar texts land near each other.", aka: ["embeddings", "embed"] },
    { term: "vector", def: "An ordered list of numbers; here, the numeric form of a text's meaning.", aka: ["vectors"] },
    { term: "vector store", def: "A database built to find the stored vectors nearest a query vector, fast.", aka: ["vector database", "vector databases", "vector stores"] },
    { term: "RAG", def: "Retrieval-Augmented Generation — fetch relevant documents, then answer using them.", aka: ["retrieval-augmented generation", "retrieval augmented generation"] },
    { term: "fine-tuning", def: "Continuing to train a model on your own data so new behaviour lives in its weights.", aka: ["fine-tune", "fine-tuned", "finetuning"] },
    { term: "agent", def: "A program that lets a model decide which tools to call, in what order, to reach a goal.", aka: ["agents", "agentic"] },

    // — w01d2: orientation, Agile & Git —
    { term: "repository", def: "A folder whose full change history Git tracks in a hidden .git directory.", aka: ["repo", "repositories"] },
    { term: "staging area", def: "The holding area where you put changes with git add before they become part of the next commit.", aka: ["staged", "git index"] },
    { term: "remote", def: "A copy of a repository hosted elsewhere (such as GitHub) that you push to and pull from.", aka: ["origin"] },
    { term: "SDLC", def: "Software Development Life Cycle — the stages software goes through from idea to retirement: plan, design, build, test, deploy, maintain.", aka: ["software development life cycle"] },
    { term: "Scrum", def: "An Agile framework that delivers work in short fixed-length Sprints with defined roles, events and artifacts.", aka: ["scrum framework"] },
    { term: "sprint", def: "A fixed time-box of one month or less in which a Scrum team turns backlog items into a usable increment." },
    { term: "story point", def: "A relative, unit-less estimate of how much effort a backlog item takes compared with other items, not a number of hours." },
    { term: "Jupyter notebook", def: "A browser document of code and text cells where each code cell runs in a live kernel and shows its output underneath.", aka: ["notebook", "Jupyter", ".ipynb"] },
    { term: "Agile", def: "A way of building software in short iterations that each deliver working software and welcome changing requirements, as set out in the 2001 Agile Manifesto.", aka: ["Agile Manifesto", "agile methodology"] },
    { term: "waterfall", def: "A sequential delivery model where each SDLC phase is finished and signed off before the next begins, so working software appears only at the end.", aka: ["waterfall model"] },
    { term: "backlog", def: "The ordered list of everything the product might need, owned by the Product Owner; the Sprint Backlog is the slice the team commits to for one Sprint.", aka: ["product backlog", "sprint backlog"] },
    { term: "Daily Scrum", def: "A 15-minute event where the Developers inspect progress toward the Sprint Goal and plan the next day's work.", aka: ["stand-up", "standup", "daily stand-up"] },
    { term: "DVCS", def: "Distributed Version Control System — every clone holds the full history, so commits, branches and logs work offline and only push, pull and fetch touch the network.", aka: ["distributed version control", "distributed version control system"] },
    { term: "merge conflict", def: "What Git reports when both branches changed the same lines; it writes the three conflict markers into the file so you can edit, stage and commit the version you want.", aka: ["conflict markers"] },
    { term: "fast-forward", def: "A merge where the target branch has no new commits of its own, so Git simply moves the branch pointer forward and creates no merge commit.", aka: ["fast-forward merge", "ff merge"] },
    { term: "upstream", def: "The remote branch a local branch tracks, set by git push -u, so that plain git push and git pull know where to go.", aka: ["upstream branch", "tracking branch"] },

    // — w01d3: Python basics —
    { term: "PEP 8", def: "The official Python style guide that a team adopts as its shared contract for names, layout and comments.", aka: ["PEP8", "Python style guide"] },
    { term: "snake_case", def: "A naming style that writes identifiers in lowercase words joined by underscores, used for Python variables and functions.", aka: ["snake case", "lower_case_with_underscores"] },
    { term: "docstring", def: "A string literal placed first in a module, function or class that documents what it is for and is readable at runtime.", aka: ["docstrings", "module docstring"] },
    { term: "f-string", def: "A string literal prefixed with f whose braces hold expressions and optional format specs that are evaluated when the line runs.", aka: ["f-strings", "formatted string literal", "formatted string literals"] },
    { term: "operator precedence", def: "The fixed ranking that decides which operator in an expression is applied first when there are no parentheses.", aka: ["precedence", "order of operations"] },
    { term: "short-circuit evaluation", def: "The rule that and/or stop evaluating as soon as the result is known and return one of their operands rather than a pure True or False.", aka: ["short-circuit", "short circuit", "short-circuiting"] },
    { term: "standard streams", def: "The three channels every process gets, stdin for input, stdout for normal output and stderr for warnings and errors.", aka: ["stdin", "stdout", "stderr"] },

    // — w01d4: data types —
    { term: "truthiness", def: "How Python decides whether any value counts as True or False in a condition or `bool()` call: empty containers, zero and `None` are false, nearly everything else is true.", aka: ["truthy", "falsy", "truth value"] },
    { term: "mutable", def: "An object whose contents can change in place after it is created, such as a list, set or dict, unlike a str, tuple or int.", aka: ["mutability"] },
    { term: "aliasing", def: "Two names bound to the same object, so changing it through one name shows up through the other.", aka: ["alias", "aliases"] },
    { term: "hashable", def: "An object with a fixed hash value for its lifetime, which is what lets it be a set member or a dict key.", aka: ["hashability"] },
    { term: "floating-point error", def: "The tiny rounding gap that appears because binary floats cannot store most decimal fractions exactly, so `0.1 + 0.2` is not `0.3`.", aka: ["float precision", "rounding error"] },
    { term: "naive datetime", def: "A datetime with no time zone attached, so it names a clock reading but not an exact moment.", aka: ["naive datetimes"] },
    { term: "namespace", def: "A mapping from names to objects, such as a module's globals, that decides which object a name refers to at that point.", aka: ["namespaces"] },
    { term: "bytes", def: "An immutable sequence of integers from 0 to 255, the raw form that text becomes after `.encode()`.", aka: ["byte string"] },

    // — w01d5: control flow, functions & classes —
    { term: "guard clause", def: "An early `if` that handles a bad or special case and returns or continues at once, so the main logic stays unnested below it.", aka: ["early return", "guard clauses"] },
    { term: "lambda", def: "A one-expression anonymous function written inline, most often as the `key=` argument of `sorted()`.", aka: ["lambda expression", "anonymous function"] },
    { term: "LEGB rule", def: "The order Python searches for a name: local, enclosing, global, built-in.", aka: ["LEGB", "variable scope", "name lookup order"] },
    { term: "mutable default argument", def: "A default such as `history=[]` that Python creates once at definition time and so shares across every call that omits it.", aka: ["mutable default", "default argument trap"] },
    { term: "method override", def: "A subclass redefining a method it inherited so that calls on its objects run the new version, optionally reaching the parent's through `super()`.", aka: ["override", "overriding", "super()"] },
    { term: "__repr__", def: "The special method that returns the developer-facing string for an object, used by `print()` when no `__str__` exists.", aka: ["repr", "dunder repr"] },
    { term: "instance attribute", def: "A value stored on one object through `self`, as opposed to a class attribute shared by all objects of the class.", aka: ["self attribute", "class attribute"] },

    // — week 2: modules, exceptions, testing, collections, pandas & plotting —
    { term: "logging level", def: "A label (DEBUG, INFO, WARNING, ERROR, CRITICAL) on each log message, plus a threshold below which messages are dropped.", aka: ["log level", "log levels", "severity level"] },
    { term: "logger", def: "A named object that code calls to record events, which the logging system routes to handlers such as the console.", aka: ["loggers", "getLogger"] },
    { term: "regular expression", def: "A compact pattern language for finding or replacing text that follows a shape, such as a ticket reference or an email address.", aka: ["regex", "regexes", "regexp", "regular expressions"] },
    { term: "pip", def: "The tool that downloads and installs Python packages from an index into the active environment.", aka: ["pip install"] },
    { term: "PyPI", def: "The public online index that pip downloads packages from.", aka: ["Python Package Index"] },
    { term: "requirements file", def: "A text file listing the packages and versions a project needs so another machine can install the same set.", aka: ["requirements.txt", "pinned dependencies", "pinning"] },
    { term: "linter", def: "A tool that reads source code without running it and reports style problems and likely mistakes.", aka: ["linters", "linting", "pylint"] },
    { term: "__name__ guard", def: "The `if __name__ == \"__main__\":` test that runs code only when a file is run directly, not when it is imported.", aka: ["main guard", "name guard", "__main__"] },
    { term: "traceback", def: "The report Python prints when an exception is not handled, listing the chain of calls with the most recent last and the error on the final line.", aka: ["stack trace", "backtrace"] },
    { term: "try-except", def: "A statement that runs a block of code and, if a named exception is raised in it, runs a handler instead of ending the program.", aka: ["try/except", "exception handler", "exception handling"] },
    { term: "context manager", def: "An object used with a with statement that sets something up on entry and always cleans it up on exit, such as closing a file.", aka: ["with statement", "with block"] },
    { term: "file mode", def: "The string passed to open() that says whether a file is read, written, appended to or exclusively created, and whether as text or bytes.", aka: ["open mode"] },
    { term: "serialization", def: "Converting an in-memory object into text or bytes that can be stored or sent, so it can be rebuilt later.", aka: ["serialize", "serialise", "deserialization", "round trip"] },
    { term: "ISO 8601", def: "The international standard text format for dates and times, such as 2026-10-20T09:00:00, which sorts correctly and is how dates are stored in JSON.", aka: ["ISO date", "isoformat"] },
    { term: "exception chaining", def: "Raising a new exception with raise ... from err so the traceback keeps the original error as its direct cause.", aka: ["raise from", "direct cause"] },
    { term: "assertion", def: "A statement that a condition must be true, which stops the test with a failure report when it is false.", aka: ["assert", "asserts", "assertions"] },
    { term: "fixture", def: "A function marked with `@pytest.fixture` that builds test data or set-up once per test and hands it to any test that names it as a parameter.", aka: ["fixtures", "pytest fixture"] },
    { term: "test pyramid", def: "A picture of a healthy test suite with many fast unit tests at the base, fewer integration tests in the middle and a few end-to-end tests at the top.", aka: ["testing pyramid"] },
    { term: "decorator", def: "A line starting with `@` above a `def` that passes the function below it through another function, which can register or change it.", aka: ["decorators", "@ syntax"] },
    { term: "parametrize", def: "A pytest marker that runs one test function once for each set of inputs and expected values in a list.", aka: ["parametrise", "parametrized test", "parameterized test"] },
    { term: "NumPy", def: "A third-party Python library whose main object is the array, a fixed-type container that supports arithmetic on every element at once." },
    { term: "array", def: "A NumPy container holding same-typed values in a fixed shape, written `np.array([...])` and also called an ndarray.", aka: ["arrays", "ndarray", "np.array"] },
    { term: "vectorisation", def: "Applying an operation to a whole array in one expression, such as `arr * 2`, instead of looping over the elements.", aka: ["vectorization", "vectorised", "vectorized"] },
    { term: "Counter", def: "A dictionary subclass from the collections module that counts how many times each item appears.", aka: ["collections.Counter", "counter object"] },
    { term: "namedtuple", def: "A tuple whose positions also have names, so a field is read as row.status as well as row[2].", aka: ["named tuple", "named tuples", "namedtuples"] },
    { term: "defaultdict", def: "A dictionary that builds a starting value, such as an empty list, the first time a missing key is used.", aka: ["default dict", "default dictionaries"] },
    { term: "deque", def: "A double-ended queue that adds and removes items at either end quickly.", aka: ["double-ended queue", "deques"] },
    { term: "DataFrame", def: "The pandas table of labelled rows and columns, where each column holds one kind of value.", aka: ["data frame", "dataframes", "df"] },
    { term: "Series", def: "One column of a pandas DataFrame: a labelled sequence of values of one type.", aka: ["pandas Series", "series object"] },
    { term: "NaN", def: "The \"not a number\" value pandas uses to mark a missing number.", aka: ["NaN value", "not a number", "missing value"] },
    { term: "figure", def: "The whole Matplotlib canvas that holds one or more plot areas and is what gets saved to an image file.", aka: ["plt.figure"] },
    { term: "axes", def: "One plot area inside a figure, with its own x and y axis, title, labels and drawn marks.", aka: ["ax", "subplot"] },
    { term: "data visualization", def: "Turning data into a chart so that one comparison or trend can be seen at a glance.", aka: ["dataviz", "charting", "plotting"] },
    { term: "bar chart", def: "A chart that draws one bar per category with the bar's length showing its value.", aka: ["bar graph", "bar plot"] },
    { term: "RDBMS", def: "A relational database management system is the server program, such as MySQL, that stores data as related tables and answers queries about it.", aka: ["relational database", "relational database management system", "relational model"] },
    { term: "SQL", def: "Structured Query Language is the standard language for describing, changing and asking questions of the data in a relational database.", aka: ["Structured Query Language"] },
    { term: "Docker image", def: "A read-only package of files and settings, such as mysql:9.7, from which containers are started.", aka: ["image", "images", "container image"] },
    { term: "container", def: "An isolated running process started from an image, with its own filesystem, which is deleted along with the container unless data is kept in a volume.", aka: ["containers", "Docker container"] },
    { term: "Docker volume", def: "A named storage area managed by Docker and mounted into a container so the data outlives the container.", aka: ["named volume", "volumes"] },
    { term: "ERD", def: "An entity relationship diagram draws each kind of thing as a box of attributes and each relationship as a line between boxes, before any table is created.", aka: ["entity relationship diagram", "ER diagram", "entity-relationship diagram"] },
    { term: "crow's foot", def: "The fork drawn at the \"many\" end of an ERD line, so a line with a single bar at customers and a fork at tickets reads as one customer to many tickets.", aka: ["crow's-foot notation"] },
    { term: "DDL", def: "Data Definition Language: the SQL statements (CREATE, ALTER, DROP, TRUNCATE) that define or change the structure of tables and databases.", aka: ["data definition language"] },
    { term: "DML", def: "Data Manipulation Language: the SQL statements (INSERT, UPDATE, DELETE) that add, change or remove the rows inside tables.", aka: ["data manipulation language"] },
    { term: "DQL", def: "Data Query Language: the SQL statement SELECT, which reads rows without changing them.", aka: ["data query language"] },
    { term: "DCL", def: "Data Control Language: the SQL statements (GRANT, REVOKE) that give or take away what an account may do.", aka: ["data control language", "GRANT", "REVOKE"] },
    { term: "TCL", def: "Transaction Control Language: the SQL statements (START TRANSACTION, COMMIT, ROLLBACK, SAVEPOINT) that group changes so they apply or vanish together.", aka: ["transaction control language", "rollback", "savepoint"] },
    { term: "autocommit", def: "The MySQL default in which every statement outside a transaction is saved the moment it runs.", aka: ["auto-commit"] },
    { term: "least privilege", def: "Giving an account only the permissions its job needs, so a mistake or a leaked password does less damage.", aka: ["principle of least privilege"] },
    { term: "composite key", def: "A primary key made of two or more columns whose combination, not each column, must be unique.", aka: ["composite primary key", "compound key"] },
    { term: "candidate key", def: "A minimal set of columns that could uniquely identify a row, from which one is chosen as the primary key.", aka: ["candidate keys"] },
    { term: "alternate key", def: "A candidate key not chosen as the primary key, declared UNIQUE NOT NULL.", aka: ["alternate keys", "secondary key"] },
    { term: "referential integrity", def: "The guarantee that every foreign key value matches an existing parent row or is NULL.", aka: ["foreign key integrity"] },
    { term: "constraint", def: "A rule declared on a table that the database enforces on every write.", aka: ["integrity constraint"] },
    { term: "cascade", def: "A foreign key action that applies a parent's delete or update to its child rows.", aka: ["ON DELETE CASCADE", "cascading delete"] },
    { term: "bridge table", def: "A table of two foreign keys that links two tables in a many-to-many relationship.", aka: ["junction table", "link table", "association table"] },
    { term: "surrogate key", def: "A meaningless generated id used as the primary key instead of a real-world value.", aka: ["surrogate id"] },
    { term: "subquery", def: "A SELECT written inside another SQL statement whose result the outer statement uses as a value, a list or a temporary table.", aka: ["subqueries", "nested query", "inner query"] },
    { term: "aggregate function", def: "A SQL function such as COUNT, SUM or AVG that turns many rows into a single value per group.", aka: ["aggregate functions", "aggregation"] },
    { term: "outer join", def: "A join that keeps rows with no match on one or both sides and fills the missing columns with NULL.", aka: ["left join", "right join", "left outer join", "right outer join", "full outer join"] },
    { term: "isolation level", def: "The setting that decides how much of other transactions' unfinished or newly committed work a transaction can see.", aka: ["isolation levels", "transaction isolation"] },
    { term: "scalar function", def: "A SQL function such as CONCAT or DATE_ADD that returns one value for each input row.", aka: ["scalar functions"] },
    { term: "dirty read", def: "Reading a change that another transaction has made but not yet committed and may still undo.", aka: ["dirty reads"] },
    { term: "common table expression", def: "A named temporary result defined with WITH at the top of a query so later parts can read from it by name.", aka: ["CTE", "CTEs", "WITH clause"] },
    { term: "window function", def: "A function that computes over a set of related rows while still returning every row, unlike an aggregate that collapses them.", aka: ["window functions", "OVER clause"] },
    { term: "trigger", def: "A routine stored with a table that the server runs automatically when a row is inserted, updated or deleted.", aka: ["triggers", "database trigger"] },
    { term: "view", def: "A named, stored SELECT that is read like a table but holds no rows of its own.", aka: ["views"] },
    { term: "stored procedure", def: "A named block of SQL kept in the database and run on demand with CALL.", aka: ["stored procedures", "procedure"] },
    { term: "user-defined function", def: "A named routine kept in the database that takes inputs and returns one value, usable inside a query.", aka: ["UDF", "stored function"] },
    { term: "index", def: "A separate sorted structure on one or more columns that lets the server find rows without reading the whole table.", aka: ["indexes", "B-tree index"] },
    { term: "EXPLAIN", def: "A statement that prints how the server plans to run a query, such as a table scan or an index lookup.", aka: ["query plan", "execution plan"] },
    { term: "cloud computing", def: "Renting computing resources from a provider over a network, on demand and billed by measured use, instead of owning the hardware.", aka: ["the cloud"] },
    { term: "IaaS", def: "Infrastructure as a service: the provider supplies virtual machines, storage and networks, and the customer runs everything above them.", aka: ["infrastructure as a service"] },
    { term: "PaaS", def: "Platform as a service: the provider runs the operating system and runtime or managed engine, and the customer brings code or data.", aka: ["platform as a service"] },
    { term: "SaaS", def: "Software as a service: the provider runs a finished application that users reach through a browser or app.", aka: ["software as a service"] },
    { term: "region", def: "A geographic area in a cloud provider's network, made of several zones, such as Toronto's northamerica-northeast2.", aka: ["cloud region"] },
    { term: "availability zone", def: "An isolated deployment area inside a region with its own power and networking, so one failure does not take down the others.", aka: ["zones", "availability zones"] },
    { term: "hybrid cloud", def: "A setup that joins an organisation's own infrastructure to a public cloud so workloads and data can move between them.", aka: ["hybrid"] },
    { term: "multi-cloud", def: "Using services from more than one cloud provider for one organisation's workloads.", aka: ["multicloud"] },
    { term: "big data", def: "Data whose volume, velocity or variety is too great for one machine and an ordinary database to store and process well.", aka: ["big-data", "five V's"] },
    { term: "batch processing", def: "Processing a bounded set of data collected over a period in one scheduled run that then ends.", aka: ["batch job", "batch jobs"] },
    { term: "stream processing", def: "Processing an unbounded flow of events continuously as each one arrives.", aka: ["streaming pipeline", "streaming pipelines"] },
    { term: "distributed storage", def: "Keeping data split and copied across many machines so capacity grows by adding machines and one failure loses nothing.", aka: ["distributed file system"] },
    { term: "semi-structured data", def: "Data that carries its own structure through keys or tags, such as JSON or XML, without a fixed table schema.", aka: ["semi structured", "semistructured"] },
    { term: "columnar format", def: "A file or table layout that stores each column's values together so a query reads only the columns it needs.", aka: ["column-oriented", "columnar file"] },
    { term: "data lifecycle", def: "The stages data passes through from generation to deletion: collection, storage, processing, analysis, sharing and archival between.", aka: ["data life cycle", "lifecycle stages"] },
    { term: "JSON lines", def: "A text file holding one complete JSON object per line.", aka: ["newline-delimited JSON", "NDJSON", "JSONL"] },
    { term: "schema-on-write", def: "Checking and typing data against a fixed table schema at the moment it is loaded, as a warehouse does, instead of when it is read.", aka: ["schema on write"] },
    { term: "data mart", def: "A subject-focused slice of warehouse data built for one team, such as support managers.", aka: ["data marts", "dependent data mart", "independent data mart"] },
    { term: "operational data store", def: "A short-history, frequently refreshed copy that integrates current data from operational systems for day-to-day reports.", aka: ["ODS"] },
    { term: "denormalization", def: "Deliberately storing copies of values or nesting related rows together so analytical queries need fewer joins.", aka: ["denormalisation", "denormalize", "denormalise", "denormalized"] },
    { term: "data cleansing", def: "The steps that fix or reject missing, duplicate, invalid and inconsistently formatted rows before they are loaded into a warehouse.", aka: ["data cleaning", "data quality"] },
    { term: "slot", def: "BigQuery's unit of computing capacity, which a query's stages are scheduled over.", aka: ["slots", "slot usage"] },
    { term: "dataset", def: "The BigQuery container that groups tables and views in a project and carries a location and a default table expiration.", aka: ["datasets", "BigQuery dataset"] },
    { term: "staging table", def: "A table that holds extracted data exactly as it arrived, before cleansing and modelling.", aka: ["staging tables", "raw staging"] },
    { term: "fact table", def: "The central table of a dimensional model, with one row per event or measurement at a stated grain, holding keys to dimensions and numeric measures.", aka: ["fact tables", "fact"] },
    { term: "dimension table", def: "A table of descriptive attributes (who, what, where, when) that a fact table points to and that queries filter and group by.", aka: ["dimension tables", "dimension", "dimensions"] },
    { term: "grain", def: "What exactly one row of a fact table represents, such as one ticket event, stated before any column is chosen.", aka: ["granularity", "fact grain"] },
    { term: "star schema", def: "A dimensional model with one fact table joined directly to denormalised dimension tables, drawn like a star.", aka: ["star schemas", "star"] },
    { term: "snowflake schema", def: "A star whose dimensions are further normalised into linked lookup tables, trading extra joins for less repetition.", aka: ["snowflake", "snowflaked"] },
    { term: "slowly changing dimension", def: "A dimension whose attribute values change rarely, with a rule (type 0 to 6) for what happens to the old value.", aka: ["SCD", "SCDs", "SCD type 2"] },
    { term: "partition pruning", def: "A warehouse skipping the partitions a filter on the partition column rules out, so fewer bytes are scanned and billed.", aka: ["pruning", "pruned partitions"] },
    { term: "clustered table", def: "A table whose storage is sorted by up to four chosen columns, so a filter on them reads fewer blocks.", aka: ["clustering", "cluster columns"] },
    { term: "watermark", def: "The highest id or timestamp a job has already loaded, read at the start of a run so it extracts only newer rows.", aka: ["high-water mark", "load watermark"] },
    { term: "incremental load", def: "A run that extracts and loads only the rows added since the last run instead of the whole source.", aka: ["delta load", "incremental extract"] },
    { term: "idempotent", def: "Describes a job whose repeated run leaves the data exactly as one run did.", aka: ["idempotency", "safe to rerun"] },
    { term: "reject", def: "A record that fails a validation rule and is saved in a separate table with the reason instead of being loaded or silently dropped.", aka: ["rejects", "rejected row", "reject table"] },
    { term: "external table", def: "A BigQuery table whose data stays in a source such as a Google Sheet or Cloud Storage and is read at query time.", aka: ["external data source"] },
    { term: "federated query", def: "A query that BigQuery sends to an outside database through a connection and joins with its own tables.", aka: ["federated queries", "EXTERNAL_QUERY"] },
    { term: "query parameter", def: "A named placeholder such as @kind in SQL whose value is sent separately from the statement text.", aka: ["parameterized query", "named parameter", "bind variable"] },
    { term: "load log", def: "A table with one row per job run recording when it ran and how many rows were read, loaded and rejected.", aka: ["run log", "audit table"] },
    { term: "machine learning", def: "Building a program by training a model on example data instead of writing every rule by hand.", aka: ["ML"] },
    { term: "deep learning", def: "Machine learning with neural networks that have more than one hidden layer, the approach behind most generative AI.", aka: ["DL", "deep neural network"] },
    { term: "generative AI", def: "AI models that create new content, such as text, code or images, from what a user types in.", aka: ["GenAI", "gen AI", "GAI"] },
    { term: "zero-shot prompting", def: "Asking a model to do a task with no example of the answer you want in the prompt.", aka: ["zero-shot", "zero-shot prompt"] },
    { term: "few-shot prompting", def: "Putting a few worked examples of input and correct answer in the prompt so the model copies their pattern and format.", aka: ["few-shot", "multishot prompting", "few-shot examples"] },
    { term: "temperature", def: "A sampling setting that controls how much randomness goes into picking each next token, from near-repeatable to varied.", aka: ["sampling temperature"] },
    { term: "system prompt", def: "Instructions placed before the user's input that set the model's role, rules and output format for the whole conversation.", aka: ["system instructions", "system message", "instruction block"] },
    { term: "PII", def: "Personally identifiable information: anything that identifies a person, such as a name with an email address, which never goes into a public chat.", aka: ["personally identifiable information", "personal information"] },
    { term: "encoder model", def: "A language model that reads a whole text in both directions to understand or label it, such as BERT, rather than writing new text.", aka: ["encoder-only model", "encoder models", "bidirectional model"] },
    { term: "decoder model", def: "A language model that writes text one token at a time from the tokens before it, such as GPT, Claude and Llama.", aka: ["decoder-only model", "decoder models", "autoregressive model", "causal language model"] },
    { term: "open-weights model", def: "A model whose trained weights can be downloaded under a licence and run on your own machine or server, as opposed to a hosted model reached over the network.", aka: ["open-weight model", "open weights", "self-hosted model"] },
    { term: "chain-of-thought prompting", def: "Asking a model to write out its intermediate reasoning steps before its answer so each step can be checked.", aka: ["chain of thought", "chain-of-thought", "CoT"] },
    { term: "prompt chaining", def: "Splitting a task into a sequence of small prompts where each prompt's output becomes the next prompt's input.", aka: ["sequential prompting", "prompt chain", "chained prompts"] },
    { term: "prompt library", def: "A shared, version-controlled collection of a team's reviewed prompts, usually one file per prompt in the repository.", aka: ["prompt libraries", "prompt file", "prompt files"] },
    { term: "prompt injection", def: "An attack where text the model reads, such as a customer-supplied ticket title, contains instructions that change what the model does.", aka: ["indirect prompt injection", "direct prompt injection", "injected instruction"] },
    { term: "API key", def: "A secret string a program sends with each request to a hosted model's API that identifies and bills the account, kept in an environment variable and never in code.", aka: ["API keys", "secret key", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"] },
    { term: "pair programming", def: "Two people working on one task at one screen, one typing (the driver) while the other reviews and steers (the navigator).", aka: ["pairing", "driver", "navigator"] },
    { term: "inline suggestion", def: "Dimmed code an editor assistant shows at the cursor as you type, added to the file only if you accept it.", aka: ["inline suggestions", "code completion", "ghost text"] },
    { term: "next edit suggestion", def: "An editor assistant's guess at where your next change goes and what it is, based on the edit you just made.", aka: ["next edit suggestions", "NES"] },
    { term: "content exclusion", def: "A Copilot setting that stops the assistant from reading chosen files, so they never inform its suggestions or chat replies.", aka: ["excluded files", "file exclusion"] },
    { term: "telemetry", def: "Usage and error data a program sends back to its maker, controlled in VS Code by one setting and separately by each extension.", aka: ["usage data", "telemetryLevel"] },
    { term: "off-by-one error", def: "A bug where a comparison or count is wrong by exactly one step, such as < written where <= was meant at a boundary.", aka: ["off-by-one", "boundary bug", "fencepost error"] },
    { term: "slash command", def: "A short command typed in an assistant's chat panel, such as /tests or /explain, that runs a ready-made request on the selected code.", aka: ["slash commands"] },
    { term: "code injection", def: "An attack where input a program trusts is run as part of a command, such as user text pasted into an SQL string.", aka: ["SQL injection", "injection attack"] },
    { term: "hard-coded credential", def: "A password, key or token written into the source code, so anyone who reads the code or its history can use it.", aka: ["hardcoded password", "hard-coded secret"] },
    { term: "insecure default", def: "A setting that ships switched to the unsafe choice and stays that way unless someone changes it.", aka: ["unsafe default", "insecure defaults"] },
    { term: "refactoring", def: "Changing how code is written inside without changing what it does from the outside.", aka: ["refactor", "refactored"] },
    { term: "copyleft", def: "A licence rule that anyone who shares a changed version of the code must share it under the same licence with its source.", aka: ["copyleft licence", "copyleft license", "GPL"] },
    { term: "permissive licence", def: "An open-source licence that lets anyone reuse the code, even in closed products, as long as the notice is kept.", aka: ["permissive license", "MIT license"] },
    { term: "static analysis", def: "Checking code for bugs and risky patterns by reading it with a tool, without running it.", aka: ["static analyser", "SAST", "Bandit"] },
    { term: "overreliance", def: "Trusting a model's output so much that it is used without being checked.", aka: ["over-reliance", "automation bias"] },
    { term: "business case", def: "The one or two paragraphs that say who the client is, what they want to know and why it matters to them, written so a non-technical manager can read it.", aka: ["problem statement"] },
    { term: "finding title", def: "A slide or chart title written as a full sentence stating what the data shows, instead of a topic or a column name.", aka: ["headline title", "action title", "sentence headline"] },
    { term: "stakeholder", def: "A person who has an interest in a project's outcome and decides or is affected by what it recommends, such as a client's manager.", aka: ["stakeholders", "key stakeholders"] },
    { term: "STAR method", def: "A way to answer an interview question with a past story in four parts: the situation, the task you owned, the actions you took, and the result.", aka: ["situation task action result", "STAR answer"] },
    { term: "behavioural question", def: "An interview question that asks how you handled a real past situation, usually opening \"Tell me about a time\".", aka: ["behavioral question", "behavioural interview", "behavioral interview"] },
    { term: "cached result", def: "A query result BigQuery keeps for about a day and returns again, free, when exactly the same query text is run.", aka: ["query cache", "cache hit", "results cached"] },
    { term: "saved query", def: "A query stored by name in the BigQuery console so it can be opened and run again without retyping it.", aka: ["saved queries"] },
    { term: "supervised learning", def: "Learning from examples that each come with a known correct answer, so the model can be scored against it.", aka: ["supervised"] },
    { term: "unsupervised learning", def: "Finding structure in data that has no label, such as natural groups.", aka: ["unsupervised"] },
    { term: "regression", def: "A task that predicts a number, such as a price or a delivery time.", aka: ["regression model","regression models"] },
    { term: "classification", def: "A task that predicts which category a sample belongs to, such as spam or not spam.", aka: ["classifier","classifiers"] },
    { term: "least squares", def: "Choosing the line whose sum of squared misses between prediction and true value is smallest.", aka: ["ordinary least squares","OLS"] },
    { term: "residual", def: "The gap between a true value and the model's prediction for one sample.", aka: ["residuals"] },
    { term: "train/test split", def: "Dividing the data so the model is fitted on one part and scored on rows it never saw.", aka: ["train test split","test set","held-out data"] },
    { term: "underfitting", def: "When a model is too simple to capture the pattern and scores poorly on both training and test data.", aka: ["underfit","underfits"] },
    { term: "decision tree", def: "A model that predicts by asking a chain of yes/no threshold questions about the features, one question per branch.", aka: ["decision trees","tree classifier"] },
    { term: "centroid", def: "The mean position of all the points in a cluster, used by k-means as the cluster's centre.", aka: ["centroids","cluster centre","cluster center"] },
    { term: "k-means", def: "A clustering algorithm that repeats \"assign each point to its nearest centroid, then move each centroid to the mean of its points\" until nothing moves.", aka: ["k-means clustering","KMeans"] },
    { term: "inertia", def: "The sum of squared distances from every point to its cluster's centroid, which k-means tries to make small.", aka: ["within-cluster sum of squares"] },
    { term: "linkage", def: "The rule that decides how far apart two clusters are, such as the closest pair, the farthest pair or the average of all pairs.", aka: ["single linkage","complete linkage","average linkage"] },
    { term: "dendrogram", def: "A tree diagram that shows which clusters merged and at what distance during hierarchical clustering.", aka: ["dendrograms"] },
    { term: "silhouette score", def: "A number from -1 to +1 that says how well each point fits its own cluster compared with the nearest other cluster.", aka: ["silhouette coefficient"] },
    { term: "DBSCAN", def: "A clustering algorithm that grows clusters from dense regions of points and labels isolated points as noise.", aka: ["density-based clustering"] },
    { term: "convolution", def: "A small grid of numbers (a kernel) slides across an image and produces a new grid that lights up where the pattern appears, which in deep learning is cross-correlation with the kernel unflipped.", aka: ["cross-correlation","convolutional layer","Conv2D"] },
    { term: "max pooling", def: "A step that shrinks a grid by keeping only the largest value in each small window, such as 2 by 2.", aka: ["pooling","MaxPooling2D"] },
    { term: "forward pass", def: "Running an input through a network's layers in order to get its output, with no learning involved.", aka: ["forward propagation"] },
    { term: "bag of words", def: "A way to turn text into numbers by counting how often each vocabulary word appears, ignoring word order.", aka: ["BoW","word counts","CountVectorizer"] },
    { term: "TF-IDF", def: "A word-count score that rewards words frequent in one text and rare across all texts, so common words count for less.", aka: ["TfidfVectorizer","term frequency-inverse document frequency"] },
    { term: "n-gram", def: "A run of n neighbouring words (a bigram is two) treated as one vocabulary entry so some word order is kept.", aka: ["n-grams","bigram","bigrams","ngram_range"] },
    { term: "eager execution", def: "TensorFlow 2's default mode, where each operation runs at once and returns a real value you can print.", aka: ["eager mode","eagerly"] },
    { term: "tf.function", def: "A decorator that traces a Python function into a TensorFlow graph so repeated calls run the graph instead of the Python code.", aka: ["@tf.function","graph execution"] },
    { term: "computation graph", def: "A set of operations (nodes) joined by the tensors that flow between them (edges), which TensorFlow can optimise and run without Python.", aka: ["dataflow graph","tf.Graph"] },
    { term: "tracing", def: "The first call of a tf.function with a new input shape or dtype, when Python runs once to record the graph.", aka: ["retracing","trace"] },
    { term: "reduction", def: "An operation such as sum, mean or max that collapses one or more dimensions of a tensor into fewer values.", aka: ["reduce","reduce_sum","reduce_mean"] },
    { term: "TensorBoard", def: "A browser dashboard that reads log files and shows a traced graph, and later training curves.", aka: ["Graphs tab"] },
    { term: "Keras", def: "The high-level API for building and training neural networks on top of TensorFlow.", aka: ["tf.keras"] },
    { term: "activation function", def: "A function applied to a neuron's weighted sum that sets the neuron's output and makes a network non-linear.", aka: ["activation","activations"] },
    { term: "perceptron", def: "The simplest neuron: a weighted sum plus a bias passed through a step, trained by nudging weights after each wrong answer.", aka: ["perceptrons"] },
    { term: "weights and bias", def: "The numbers a neuron learns: one weight per input that scales it, plus a bias that shifts the sum.", aka: ["weight","bias term"] },
    { term: "learning rate", def: "The size of each correction applied to the weights during training.", aka: ["step size","eta"] },
    { term: "tf.Variable", def: "A TensorFlow value that keeps its shape and type but can be changed in place with assign, which is how a model holds the weights it learns.", aka: ["tf.Variables","TensorFlow variable"] },
    { term: "Dense layer", def: "A layer in which every output is a weighted sum of all the inputs plus a bias, passed through an activation function.", aka: ["Dense","fully connected layer"] },
    { term: "loss function", def: "One number that says how wrong a model's predictions are, which training tries to make smaller.", aka: ["loss","cost function","error function"] },
    { term: "cross-entropy", def: "The loss used when the answer is a class: it is small when the model gives the true class a high probability and grows fast when it is confident and wrong.", aka: ["log loss","binary cross-entropy"] },
    { term: "gradient descent", def: "Repeatedly nudging each weight a small step in the direction that lowers the loss.", aka: ["steepest descent","downhill steps"] },
    { term: "backpropagation", def: "The method that works out each weight's share of the loss by passing it backward through the layers so gradient descent can update it.", aka: ["backprop","backward pass"] },
    { term: "multi-layer perceptron", def: "A network of Dense layers with at least one hidden layer between input and output.", aka: ["MLP","feedforward network"] },
    { term: "confusion matrix", def: "A table of true classes against predicted classes that shows which classes get mistaken for which.", aka: ["confusion matrices"] },
    { term: "precision", def: "Of the items the model labels as a class, the share that truly belong to it.", aka: ["positive predictive value"] },
    { term: "recall", def: "Of the items that truly belong to a class, the share the model finds.", aka: ["sensitivity","true positive rate"] },
    { term: "autoencoder", def: "A network trained to rebuild its own input through a narrow middle layer, so it needs no labels and learns a short code for each input.", aka: ["autoencoders","auto-encoder"] },
    { term: "bottleneck", def: "The narrow layer in the middle of an autoencoder whose few numbers are all the decoder gets to rebuild the input from.", aka: ["bottleneck layer","code layer"] },
    { term: "reconstruction error", def: "How far an autoencoder's rebuild is from the original input, averaged over the pixels or features, used as a score for how unusual an example is.", aka: ["reconstruction loss","rebuild error"] },
    { term: "restricted Boltzmann machine", def: "A two-layer network of visible and hidden units, linked across the layers but never within one, that learns hidden tastes able to rebuild its input rows.", aka: ["RBM","RBMs"] },
    { term: "collaborative filtering", def: "Recommending to a user what similar users liked, using only the table of who rated what and no facts about the items.", aka: ["collaborative filter","ratings-based recommendation"] },
    { term: "Keras Sequential model", def: "A Keras model built as a plain stack of layers in which each layer has one input and feeds the next.", aka: ["tf.keras.Sequential","Sequential API"] },
    { term: "Functional API", def: "A way to build a Keras model by calling layers on tensors like functions and wrapping the first and last in `tf.keras.Model`, which allows branches and merges a straight stack cannot.", aka: ["functional model","keras.Model(inputs, outputs)"] },
    { term: "skip connection", def: "A link that carries a layer's input past one or more layers and joins it to a later layer's output, for example with `Concatenate`.", aka: ["skip connections","shortcut connection","residual connection"] },
    { term: "batch normalization", def: "A layer that rescales its inputs to about mean 0 and spread 1 for each training batch, then applies a learned scale and offset.", aka: ["batch norm","BatchNormalization","BatchNorm"] },
    { term: "dropout", def: "A layer that switches off a random share of its values at each training step so the network cannot lean on any one of them, and does nothing when predicting.", aka: ["Dropout layer","Dropout(0.3)"] },
    { term: "early stopping", def: "Ending training when the validation loss has stopped improving for a set number of epochs, and keeping the best epoch's weights.", aka: ["EarlyStopping","patience"] },
    { term: "data leakage", def: "Letting information from the validation or test rows reach training, for example by fitting a scaler on all rows, so the evaluation looks better than the model really is.", aka: ["leakage","leak"] },
    { term: "one-hot encoding", def: "Turning a category column into one 0-or-1 column per category so a network can read it.", aka: ["one-hot","get_dummies","dummy variables"] },
    { term: "GradientTape", def: "A TensorFlow tool that records the steps of a calculation so it can then report how much each weight changed the loss.", aka: ["tf.GradientTape","tape"] },
    { term: "training loop", def: "The code that repeats forward pass, loss, gradients and weight update over every batch of every epoch, which `fit` runs for you.", aka: ["custom training loop","hand-written loop"] },
    { term: "batch", def: "The small group of rows a model sees before its weights are updated once.", aka: ["mini-batch","batch size"] },
    { term: "random seed", def: "A starting number that makes random choices, such as weight starting values and shuffles, repeat on a rerun.", aka: ["seed","random_state"] },
    { term: "log folder", def: "The folder a callback writes a run's curves into, one per run, which TensorBoard reads.", aka: ["log_dir","logdir","run folder"] },
    { term: "results table", def: "A short table kept as you go with one row per trained model and its validation numbers, so before-and-after comparisons are on record.", aka: ["experiment log"] },
    { term: "validation data", def: "Rows held back from fitting that are used to compare models and choose changes, with the test set kept for one final score.", aka: ["validation set","val set"] },
    { term: "denoising autoencoder", def: "An autoencoder given a noisy copy of each input and trained to output the clean original.", aka: ["denoising autoencoders","DAE"] },
    { term: "TextVectorization", def: "A Keras layer that turns raw strings into fixed-length lists of integer word ids using a vocabulary learned from the training texts.", aka: ["text vectorization layer"] },
    { term: "Embedding layer", def: "A trainable table in a Keras model that turns each word id into a short list of numbers learned during training.", aka: ["tf.keras.layers.Embedding","Embedding(10000, 16)"] },
    { term: "global average pooling", def: "Averaging a list of per-word vectors into one vector of the same width, so a text of any length gives a fixed-size input.", aka: ["GlobalAveragePooling1D"] },
    { term: "out-of-vocabulary token", def: "The one id a text layer gives every word that is not in its learned vocabulary.", aka: ["OOV token","[UNK]"] },
    { term: "lever", def: "One setting you change to try to improve a model, such as the hidden units, the learning rate or dropout.", aka: ["levers","improvement lever"] },
    { term: "capacity", def: "How much a network can learn, set mostly by its number of layers and units; too little underfits, too much overfits.", aka: ["model capacity"] },
    { term: "bias-variance trade-off", def: "The balance between a model too simple to fit the pattern (high bias, underfitting) and one that changes with every training set (high variance, overfitting).", aka: ["bias–variance trade-off","bias-variance tradeoff","high bias","high variance"] },
    { term: "self-attention", def: "A layer in which every position of a sequence looks at every other position at once and weighs how much each one matters to it.", aka: ["self attention"] },
    { term: "positional encoding", def: "Numbers added to each element of a sequence to mark its position, because attention alone sees no order.", aka: ["positional encodings"] },
    // — week 8: feature engineering, vector databases, semantic search, project showcase —
    { term: "feature engineering", def: "Building new input columns from existing ones, such as a monthly payment from a loan amount and its duration, and keeping each one only if it helps on validation rows.", aka: ["engineered feature", "derived feature"] },
    { term: "ordinal encoding", def: "Turning a category with a natural order into the numbers 0, 1, 2 and so on in that order, so a model can use the order.", aka: ["OrdinalEncoder", "ordinal encoder"] },
    { term: "imputation", def: "Filling a blank value with an estimate learned from the training rows, such as the column's median.", aka: ["impute", "imputer", "SimpleImputer"] },
    { term: "outlier", def: "A value far from most of a column's values, often defined as more than 1.5 interquartile ranges beyond the middle half of the data.", aka: ["outliers", "IQR rule", "1.5 IQR rule"] },
    { term: "F1 score", def: "The harmonic mean of precision and recall for one class, which is high only when both are high.", aka: ["F1", "f1-score", "F-measure", "macro F1", "weighted F1"] },
    { term: "decision threshold", def: "The probability above which a classifier answers yes, 0.5 by default, and best set from what each kind of mistake costs.", aka: ["classification threshold", "cut-off", "cutoff"] },
    { term: "regularization", def: "A penalty on large weights added to the training loss so the model stays simpler and overfits less; L1 sets some weights to zero, L2 shrinks them all.", aka: ["regularisation", "L1 regularization", "L2 regularization", "weight decay", "kernel_regularizer"] },
    { term: "cross-validation", def: "Splitting the training rows into k folds, training k times with a different fold held out each time, and reporting the mean and spread of the k scores.", aka: ["k-fold cross-validation", "stratified k-fold", "StratifiedKFold", "cross_val_score"] },
    { term: "cosine similarity", def: "A number from -1 to 1 that says how closely two vectors point the same way, ignoring their lengths, with 1 meaning the same direction.", aka: ["cosine similarities", "cosine score"] },
    { term: "similarity search", def: "Finding the stored vectors closest to a query's vector and returning them in order, nearest first.", aka: ["nearest-neighbour search", "nearest neighbor search", "vector search"] },
    { term: "brute-force search", def: "Comparing a query with every stored vector one by one, which is exact but takes longer with every row added.", aka: ["exhaustive search", "linear scan"] },
    { term: "approximate nearest neighbour index", def: "A structure, such as an HNSW graph, that finds vectors close to a query without comparing it with every stored one, trading a little accuracy for speed.", aka: ["ANN index", "HNSW index", "HNSW"] },
    { term: "PersistentClient", def: "The Chroma client that keeps its collections in a folder on disk, so they are still there after the program restarts.", aka: ["persistent client", "chromadb.PersistentClient"] },
    { term: "serverless index", def: "A Pinecone index whose storage and computing are run and scaled by Pinecone and billed by use, with no hardware chosen in advance.", aka: ["serverless indexes", "ServerlessSpec"] },
    { term: "Colab Secrets", def: "The key-icon panel in Colab that stores named values such as an API key for your account, read in a cell with userdata.get and never saved in the notebook.", aka: ["Secrets panel", "userdata.get"] },
    { term: "CRUD", def: "Short for create, read, update and delete, the four basic operations on stored records.", aka: ["CRUD operations"] },
    { term: "approximate nearest neighbour search", def: "Finding vectors close to a query without comparing it with every stored vector, accepting that a true neighbour is sometimes missed in return for speed.", aka: ["ANN", "approximate search", "approximate nearest neighbor search"] },
    { term: "upsert", def: "A write that inserts a record when its id is new and replaces the stored record when the id already exists.", aka: ["upserts", "upserted", "upserting"] },
    { term: "Pinecone namespace", def: "A named partition inside a Pinecone index; every write and query targets exactly one, so records in other namespaces are never seen.", aka: ["index namespace"] },
    { term: "metadata filter", def: "A condition on the fields stored beside each vector, such as category or year, that limits which records a similarity search may return.", aka: ["where filter", "metadata filtering", "filter expression"] },
    { term: "unit vector", def: "A vector whose length is 1, so comparing two of them depends only on their direction.", aka: ["normalised vector", "normalized vector", "length-1 vector"] },
    { term: "deletion protection", def: "A Pinecone index setting that refuses every delete request until it is switched off again.", aka: ["deletion_protection"] },
    { term: "semantic search", def: "Finding stored texts whose meaning is closest to a query by comparing their embeddings, so a match needs no shared word.", aka: ["meaning-based search", "dense retrieval"] },
    { term: "keyword search", def: "Finding stored texts that contain the query's own words, ranked by a word score such as TF-IDF or BM25.", aka: ["lexical search", "full-text search", "BM25"] },
    { term: "hybrid search", def: "Running keyword search and semantic search on the same query and merging the two rankings, so exact codes and paraphrases are both found.", aka: ["hybrid retrieval"] },
    { term: "named entity recognition", def: "A model that finds the names of real-world things in text, such as organisations, people and places, and labels each one with its kind.", aka: ["NER", "entity extraction", "doc.ents"] },
    { term: "sentence transformer", def: "A model that turns a whole sentence or short passage into one fixed-length embedding, trained so texts that mean the same land close together.", aka: ["SentenceTransformer", "sentence-transformers", "embedding model", "embedding models"] },
    { term: "max sequence length", def: "The most word pieces an embedding model reads from one text; anything past it is cut off without an error.", aka: ["max_seq_length", "truncation", "truncated"] },
    { term: "relevance set", def: "A list of test queries, each paired with the stored items a person judged correct, used to score a search with measures such as recall@k or MRR.", aka: ["check set", "recall@k", "MRR", "mean reciprocal rank"] },
    { term: "baseline", def: "The simplest model or rule a real model is compared against, such as always predicting the most common class, so a score means something.", aka: ["baseline model", "majority-class baseline", "DummyClassifier"] },
    { term: "error analysis", def: "Looking at the examples a model gets wrong and asking what they have in common, to learn where it fails and why.", aka: ["misclassified examples", "wrong predictions"] },
    { term: "model card", def: "A short document that says what a model is for, how it was evaluated, how well it does and where it should not be used.", aka: ["model cards", "model report"] },
    { term: "speaker notes", def: "Private notes attached to each slide that the presenter sees and the audience does not.", aka: ["presenter notes", "presenter view"] },
    { term: "reproducibility", def: "The property of a notebook that reruns from top to bottom on a fresh runtime and lands on the same, or very close, numbers.", aka: ["reproducible", "rerun from the top"] },
    { term: "mixed audience", def: "Listeners with different roles and different distance from the work, such as engineers and managers in one meeting.", aka: ["non-technical audience", "mixed technical audience"] },
    // — week 9 · day 3 —
    { term: "foundation model", def: "A large model trained on broad data that many applications reuse through an API instead of training their own.", aka: ["FM", "base model"] },
    { term: "Amazon Bedrock", def: "AWS's managed service for calling foundation models from many providers through one API, billed per token to your own account.", aka: ["Bedrock"] },
    { term: "Converse API", def: "Bedrock's single request and reply shape for chat models: messages in, and a message, token usage and a stop reason out.", aka: ["Converse"] },
    { term: "named profile", def: "A labelled set of AWS settings and credentials in the files under ~/.aws that a program selects with AWS_PROFILE or --profile.", aka: ["AWS profile"] },
    { term: "IAM policy", def: "A JSON document attached to an AWS identity that lists which actions it may perform on which resources.", aka: ["inline policy", "identity-based policy"] },
    { term: "prompt template", def: "A prompt with named holes such as {question} that are filled with values each time it runs.", aka: ["ChatPromptTemplate", "PromptTemplate"] },
    { term: "output parser", def: "A step that turns a model's reply message into a Python value such as a string or a list.", aka: ["StrOutputParser", "CommaSeparatedListOutputParser"] },
    { term: "grounding", def: "Telling a model to answer only from the context it was given and to say it does not know otherwise.", aka: ["grounded answer"] },
    // — week 9 · day 4 —
    { term: "document loader", def: "A LangChain class that reads one kind of source, such as a CSV file, and returns its contents as a list of `Document` objects.", aka: ["loader", "loaders", "CSVLoader"] },
    { term: "LangChain Document", def: "LangChain's unit of text: a `page_content` string, a `metadata` dict and an optional `id`, often one chunk of a larger source.", aka: ["Document object", "page_content"] },
    { term: "text splitter", def: "A tool that cuts long documents into smaller chunks that can each be embedded and retrieved on their own.", aka: ["chunking", "chunk", "chunks", "RecursiveCharacterTextSplitter"] },
    { term: "chunk overlap", def: "The number of characters that neighbouring chunks share, so a sentence cut at a boundary still appears whole in one of them.", aka: ["chunk_overlap", "overlap"] },
    { term: "ingestion", def: "The job that loads, splits, embeds and stores documents so they can be searched later, run whenever the source changes.", aka: ["ingestion pipeline", "indexing pipeline", "ingest script"] },
    { term: "cosine distance", def: "One minus the cosine similarity of two vectors, so 0 means the same direction and a lower number means closer meaning.", aka: ["distance score", "cosine space"] },
    { term: "collection", def: "A named set of records inside a Chroma database, each with an id, a vector, a text and metadata, all embedded by one model.", aka: ["Chroma collection", "collections"] },
    // — week 9 · day 5 —
    { term: "retriever", def: "An object that takes a question as text and returns a list of matching documents, usually by searching a vector store.", aka: ["retrievers", "as_retriever", "VectorStoreRetriever"] },
    { term: "Runnable", def: "LangChain's common interface for a step (a prompt, a model, a parser, a retriever or a whole chain) that can be called with invoke, batch or stream.", aka: ["Runnables", "Runnable interface"] },
    { term: "LCEL", def: "LangChain Expression Language: building a chain by joining runnables with the | operator so the output of one step becomes the input of the next.", aka: ["LangChain Expression Language", "pipe operator", "RunnableSequence"] },
    { term: "maximal marginal relevance", def: "A search mode that picks results close to the question but different from each other, trading some relevance for variety.", aka: ["MMR", "search_type=\"mmr\""] },
    { term: "multi-query retrieval", def: "Searching with the original question plus several model-written rewordings of it and keeping each document found once.", aka: ["multi-query", "MultiQueryRetriever", "query rewriting"] },
    { term: "RunnableParallel", def: "A step that runs several runnables on the same input at once and returns their outputs as a dict; a dict inside a chain becomes one.", aka: ["dict of runnables"] },
    { term: "RunnablePassthrough", def: "A step that returns its input unchanged, used to carry the question forward beside the retrieved context.", aka: ["passthrough"] },
    { term: "retrieval chain", def: "A fixed chain that retrieves documents for a question, puts them in the prompt as context and has the model answer from them.", aka: ["RAG chain", "2-step RAG"] },
    // — week 10 · day 2 —
    { term: "structured output", def: "A model reply returned as data that fits a declared schema, such as an object with named fields, instead of free text.", aka: ["with_structured_output", "structured answer"] },
    { term: "Pydantic model", def: "A Python class built on pydantic's BaseModel whose typed fields are checked when an object is made and can be described as a JSON schema.", aka: ["BaseModel", "Pydantic"] },
    { term: "field description", def: "The text given to a schema field with Field(description=...), which the model reads as the instruction for what to put in that field.", aka: ["Field(description=...)"] },
    { term: "citation check", def: "Comparing the source ids a model says it used with the ids that were actually retrieved, and flagging any that were not retrieved.", aka: ["unknown_sources", "cited sources"] },
    { term: "masking", def: "Replacing personal details such as email addresses and phone numbers with placeholders like [email] before text reaches a model or a log.", aka: ["data masking", "redaction", "mask_contact"] },
    { term: "audit trail", def: "A record kept for each answer (when, what was asked, what was retrieved and cited) that someone can read later to check what the system did.", aka: ["audit log", "audit record", "audit.jsonl"] },
    { term: "router", def: "A step that picks which branch of a program handles an input, here a model call that labels each question help_centre or other.", aka: ["routing", "router chain", "LLMRouterChain"] },
    // — week 10 · day 3 —
    { term: "conversation memory", def: "The program keeping a chat's earlier messages and sending some of them back with each new message, because the model itself keeps nothing between calls.", aka: ["chat memory", "short-term memory"] },
    { term: "chat message history", def: "An object that holds one conversation's messages in order, each marked as coming from the human, the AI or the system.", aka: ["ChatMessageHistory", "InMemoryChatMessageHistory", "message history"] },
    { term: "buffer memory", def: "Sending every earlier message of the conversation with each new one, so each call grows as the chat goes on.", aka: ["ConversationBufferMemory", "full-history memory"] },
    { term: "window memory", def: "Sending only the last few messages of the conversation, so the cost per message stays flat but older messages are forgotten.", aka: ["ConversationBufferWindowMemory", "buffer window memory", "sliding window"] },
    { term: "summary memory", def: "Replacing the older messages with a short summary written by the model and keeping only the latest messages word for word.", aka: ["ConversationSummaryMemory", "conversation summary"] },
    { term: "standalone question", def: "A follow-up message rewritten with the conversation so far so that it makes sense on its own, ready for the search.", aka: ["standalone questions", "condensed question", "contextualised question"] },
    { term: "session state", def: "Streamlit's store of values for one browser tab that survive the script running again on every click or message.", aka: ["st.session_state"] },
    { term: "fork", def: "Your own copy of someone else's repository on GitHub, which you can push to and then propose changes from with a pull request.", aka: ["forks", "forked repository", "forking"] },
    // — week 10 · day 4 —
    { term: "LangGraph", def: "A library that runs a program as a graph of steps sharing one state, with loops, branches, pauses and memory built in.", aka: ["StateGraph", "graph runtime"] },
    { term: "reducer", def: "The rule that says how a step's update to one state key joins the value already there, such as replacing it or adding to a list.", aka: ["reducers", "operator.add reducer"] },
    { term: "conditional edge", def: "A link in a graph whose next step is chosen at run time by a function that reads the state.", aka: ["conditional edges", "add_conditional_edges"] },
    { term: "checkpointer", def: "An object that saves a graph's state after each step under a thread id, so a later call can continue the same conversation or paused run.", aka: ["checkpointers", "InMemorySaver", "thread_id"] },
    { term: "interrupt", def: "A call inside a graph step that pauses the run and keeps its state until a person answers and the run is resumed.", aka: ["interrupts", "human-in-the-loop", "HITL", "Command(resume=...)"] },
    { term: "tool calling", def: "A model reply that asks the program to run a named function with given arguments instead of answering in text.", aka: ["tool call", "tool calls", "function calling", "tool use"] },
    { term: "create_agent", def: "LangChain's ready-made agent: a graph that loops between the model and its tools until the model answers without calling a tool.", aka: ["prebuilt agent", "agent loop"] },
    { term: "coroutine", def: "A function defined with async def whose call returns an object that only runs when awaited or handed to asyncio.run.", aka: ["coroutines", "async def", "ainvoke", "asyncio.run"] },
    // — week 10 · day 5 —
    { term: "supervisor pattern", def: "A multi-agent design where one coordinating agent or node chooses which worker agent runs next and every worker reports back to it.", aka: ["supervisor", "hub and spoke", "hub-and-spoke", "subagents"] },
    { term: "planner-executor-critic", def: "A multi-agent loop in which one agent plans, a second does the work and a third reviews it, sending it back until it passes or a limit is reached.", aka: ["critic loop", "evaluator-optimizer", "generator-critic"] },
    { term: "fan-out and fan-in", def: "Running the same step on several inputs in parallel (fan-out) and then combining their results into one list (fan-in).", aka: ["fan-out", "fan-in", "map-reduce", "Send API"] },
    { term: "handoff", def: "One agent passing control of the conversation directly to another agent, in LangGraph by returning a Command that names the next node.", aka: ["handoffs", "Command(goto=...)", "agent handoff"] },
    { term: "long-term memory store", def: "A key-value store, organised by namespace tuples, that keeps facts across conversations, unlike a checkpointer that keeps one conversation.", aka: ["memory store", "InMemoryStore", "cross-thread memory", "BaseStore"] },
    { term: "crew", def: "In crewAI, a team of agents, each with a role, a goal and a backstory, that works through a list of tasks in sequence or under a manager.", aka: ["crews", "crewAI crew", "kickoff"] },
    { term: "Agent2Agent protocol", def: "An open protocol under the Linux Foundation that lets agents built by different teams discover each other through an Agent Card and exchange messages and tasks over HTTP.", aka: ["A2A", "Agent Card", "agent-to-agent protocol"] },
    { term: "Model Context Protocol", def: "An open standard that lets an AI application connect to servers which expose tools, resources and prompts over JSON-RPC.", aka: ["MCP", "MCP server", "MCP client"] },
    // - week 10 day 3 and day 4 -
    { term: "graph state", def: "The dictionary of named values a LangGraph graph passes from node to node, such as a conversation's messages, its last question and its summary.", aka: ["MessagesState", "ChatState"] },
    { term: "graph node", def: "A plain function in a LangGraph graph that takes the state and returns only the keys it changes.", aka: ["graph nodes", "add_node"] },
    { term: "message trimming", def: "Choosing only the last few messages of a conversation to send to the model, while the saved conversation keeps them all.", aka: ["trim_messages", "trimming messages"] },
    { term: "RemoveMessage", def: "A LangChain marker a node returns to delete one saved message, named by its id, from the graph state.", aka: ["remove message", "RemoveMessage items"] },
    { term: "script rerun", def: "Streamlit running the whole page script again from the top after every click or chat message.", aka: ["script reruns", "rerun model"] },
    { term: "resource cache", def: "Streamlit's store for one object, such as a graph or a database connection, built once and shared by every tab of the server.", aka: ["st.cache_resource", "cache_resource"] },
    { term: "AppTest", def: "Streamlit's tool for running a page script in Python without a browser and reading back what it displayed.", aka: ["st.testing", "app testing"] },
    { term: "deprecation", def: "A library's notice that a feature still works but will be removed in a stated later version, with a pointer to what replaces it.", aka: ["deprecated", "deprecation warning"] },
    { term: "middleware", def: "Code that LangChain runs before or after an agent's model and tool calls, used to add rules such as approvals, summaries or redaction without rewriting the agent loop.", aka: ["AgentMiddleware", "before_model", "after_model", "wrap_tool_call"] },
    { term: "HumanInTheLoopMiddleware", def: "LangChain's built-in middleware that pauses an agent before chosen tool calls run and continues only when a person sends an approve, edit, reject or respond decision.", aka: ["human-in-the-loop middleware", "interrupt_on", "action_requests"] },
    { term: "SummarizationMiddleware", def: "LangChain's built-in middleware that, once a conversation passes a set size, replaces the older messages with one model-written summary and keeps the latest few word for word.", aka: ["summarization middleware"] },
    { term: "tool message", def: "The message that holds a tool's result, added to the conversation so the model can read it on its next call.", aka: ["ToolMessage"] },
    { term: "super-step", def: "One round of a LangGraph run in which every node that is ready runs, and their updates are merged into the state before the next round starts.", aka: ["superstep"] },
    { term: "TypedDict", def: "A Python way to list a dictionary's keys and the type of each for readers and type checkers, while at run time it stays a plain dict.", aka: ["typed dict"] },
    { term: "ReAct", def: "A pattern in which a model alternates between reasoning about what to do next and acting, such as calling a tool, and reads each result before its next step.", aka: ["reason and act", "ReAct loop"] },
        { term: "MLOps", def: "The practices that make training, releasing and watching machine learning models repeatable: versioned data and models, automated training, gated deployment and monitoring.", aka: ["machine learning operations", "ML operations"] },
    { term: "execution role", def: "An IAM role that SageMaker itself assumes to read training data, pull containers and write model artifacts on your behalf, unlike a user's own access keys.", aka: ["SageMaker execution role", "IAM role", "service role"] },
    { term: "training job", def: "A managed run in which SageMaker starts a machine, runs your training script inside a container, writes the model to S3 and stops the machine.", aka: ["training jobs", "SageMaker training job", "ModelTrainer", "Estimator"] },
    { term: "SavedModel", def: "TensorFlow's language-neutral export of a model's graph and weights in a folder, which TensorFlow Serving loads to answer requests.", aka: ["TensorFlow SavedModel", "saved_model.pb", "model.export"] },
    { term: "inference endpoint", def: "A named HTTPS address in front of a deployed model that returns predictions, built from a model, an endpoint configuration and the endpoint itself.", aka: ["endpoint", "real-time endpoint", "serverless endpoint", "SageMaker endpoint"] },
    { term: "cold start", def: "The extra wait on the first request after an idle period while a serverless service starts compute and loads the model.", aka: ["cold starts", "warm-up latency"] },
    { term: "Model Registry", def: "SageMaker's catalogue of model versions, grouped by problem, where each version carries an approval status that can gate deployment.", aka: ["model package group", "model version", "model package", "approval status"] },
    { term: "blue/green deployment", def: "Releasing a new model on a second fleet and shifting traffic to it all at once, as a canary or in linear steps, rolling back if an alarm fires.", aka: ["canary deployment", "linear deployment", "automatic rollback", "deployment guardrails"] },
    { term: "live run", def: "Running your application on real inputs in front of an audience, with a saved copy of an earlier run ready in case a call stalls.", aka: ["live scenario", "live run of a scenario"] },
    { term: "saved output", def: "A file in the repository holding everything one complete scenario run printed, opened in place of a live run when a call is too slow.", aka: ["saved run", "fallback output"] },
    { term: "fresh clone", def: "Cloning a repository into an empty folder and following only its README, with a new virtual environment, to prove the project runs for someone else.", aka: ["fresh-clone run", "clean clone"] },
    { term: "test scenario", def: "One written input and the result you expect from it, recorded before the run and compared with what actually happened.", aka: ["test scenarios", "scenarios.md", "expected and actual results"] },
    { term: "improvement table", def: "A before-and-after table of one change measured on the same test scenarios, with a sentence on whether it helped.", aka: ["before-and-after table"] },
    { term: "excessive agency", def: "An application that can do damage because it has more tools, permissions or freedom to act than its job needs.", aka: ["LLM06"] },
    { term: "exponential backoff", def: "Retrying a failed call after a wait that grows with each attempt, often with a little randomness added, so a busy service can recover.", aka: ["retry with backoff", "backoff and jitter"] },
    // GLOSSARY:END
  ];

  // ---- build lookup: every surface form → entry ------------------------------
  var BY_FORM = {};        // lowercased surface form → entry
  var FORMS = [];          // all surface forms, for regex (longest first)
  function addForm(form, entry) {
    var k = form.toLowerCase();
    if (!BY_FORM[k]) { BY_FORM[k] = entry; FORMS.push(form); }
  }
  GLOSSARY.forEach(function (e) {
    addForm(e.term, e);
    (e.aka || []).forEach(function (a) { addForm(a, e); });
  });
  // longest first so "context window" wins over "context"
  FORMS.sort(function (a, b) { return b.length - a.length; });

  function esc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }
  // optional trailing "s" for simple plurals; \b word boundaries
  var RE = new RegExp("\\b(" + FORMS.map(esc).join("|") + ")(s?)\\b", "gi");

  // ---- tooltip (hover) -------------------------------------------------------
  var tip;
  function ensureTip() {
    if (tip) return tip;
    tip = document.createElement("div");
    tip.className = "gloss-tip";
    tip.setAttribute("role", "tooltip");
    document.body.appendChild(tip);
    return tip;
  }
  function showTip(el) {
    var t = ensureTip();
    t.innerHTML = '<b>' + el.dataset.glossTerm + '</b>' + el.dataset.glossDef;
    t.classList.add("show");
    var r = el.getBoundingClientRect();
    var tw = t.offsetWidth, th = t.offsetHeight;
    var left = r.left + r.width / 2 - tw / 2 + window.scrollX;
    left = Math.max(10 + window.scrollX, Math.min(left, window.scrollX + document.documentElement.clientWidth - tw - 10));
    var top = r.top + window.scrollY - th - 9;
    var below = false;
    if (top < window.scrollY + 6) { top = r.bottom + window.scrollY + 9; below = true; }
    t.style.left = left + "px";
    t.style.top = top + "px";
    t.classList.toggle("below", below);
  }
  function hideTip() { if (tip) tip.classList.remove("show"); }

  // ---- glossary modal (opened by the Key-terms block or any inline term) -----
  var modal;
  function buildModal(order, found) {
    modal = document.createElement("div");
    modal.className = "gloss-modal-overlay";
    var rows = order.map(function (t) {
      var e = found[t];
      return '<div class="gm-row" data-term="' + t.toLowerCase() + '">' +
        '<dt class="gm-term">' + t + '</dt><dd class="gm-def">' + e.def + '</dd></div>';
    }).join("");
    modal.innerHTML =
      '<div class="gloss-modal" role="dialog" aria-modal="true" aria-label="Glossary">' +
        '<button class="gloss-modal-x" aria-label="Close">✕</button>' +
        '<div class="gm-k">Glossary</div>' +
        '<h2 class="gm-h">Key terms on this page</h2>' +
        '<p class="gm-sub">' + order.length + ' term' + (order.length === 1 ? '' : 's') +
          ' · plain-language definitions, shared across every page.</p>' +
        '<dl class="gm-list">' + rows + '</dl>' +
      '</div>';
    document.body.appendChild(modal);
    modal.addEventListener("click", function (e) {
      if (e.target === modal || e.target.classList.contains("gloss-modal-x")) closeModal();
    });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeModal(); });
  }
  function openModal(highlight) {
    if (!modal) return;
    modal.querySelectorAll(".gm-row.on").forEach(function (r) { r.classList.remove("on"); });
    modal.classList.add("show");
    if (highlight) {
      var row = modal.querySelector('.gm-row[data-term="' + highlight.toLowerCase() + '"]');
      if (row) {
        row.classList.add("on");
        row.scrollIntoView({ block: "center" });
      }
    } else {
      modal.querySelector(".gloss-modal").scrollTop = 0;
    }
  }
  function closeModal() { if (modal) modal.classList.remove("show"); }

  // Focus view (D-0044) reads as plain text: no tips, no modal, no tab stops on the terms.
  function quiet() { return document.documentElement.getAttribute("data-view") === "focus"; }

  function wire(el) {
    el.addEventListener("mouseenter", function () { if (!quiet()) showTip(el); });
    el.addEventListener("mouseleave", hideTip);
    el.addEventListener("focus", function () { if (!quiet()) showTip(el); });
    el.addEventListener("blur", hideTip);
    el.addEventListener("click", function (e) {
      if (quiet()) return;
      e.preventDefault();
      hideTip();
      openModal(el.dataset.glossTerm);
    });
  }

  // ---- scan the page, wrap occurrences of each term --------------------------
  var SKIP = { CODE: 1, PRE: 1, A: 1, BUTTON: 1, H1: 1, H2: 1, H3: 1, SCRIPT: 1, STYLE: 1, SVG: 1 };
  function skipNode(node) {
    for (var p = node.parentNode; p && p.nodeType === 1; p = p.parentNode) {
      if (SKIP[p.tagName]) return true;
      if (p.classList && (p.classList.contains("tag") ||
        p.classList.contains("reading-sources") ||
        p.classList.contains("gloss-term"))) return true;
    }
    return false;
  }

  function run() {
    var root = document.querySelector(".reading-col");
    if (!root) return;
    var found = {};
    var foundOrder = [];

    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) {
        if (!n.nodeValue || !n.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
        if (skipNode(n)) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    var textNodes = [];
    var tn;
    while ((tn = walker.nextNode())) textNodes.push(tn);

    // One underline per term per section.step (D-0060): the first occurrence in a step gets the tooltip, later
    // ones stay plain text, so a page with "module" 76 times is not underlined 76 times. Text outside any step
    // (the lede) is its own scope. The Key terms block still lists every term the page uses.
    var seenInScope = {};
    function scopeOf(node) {
      var el = node.parentNode;
      while (el && el.nodeType === 1 && el !== root) {
        if (el.classList && el.classList.contains("step")) return el.getAttribute("data-step") || "step";
        el = el.parentNode;
      }
      return "lede";
    }

    textNodes.forEach(function (node) {
      var text = node.nodeValue;
      var scope = scopeOf(node);
      var seen = seenInScope[scope] || (seenInScope[scope] = {});
      RE.lastIndex = 0;
      var m, hits = [];
      while ((m = RE.exec(text))) {
        var entry = BY_FORM[m[1].toLowerCase()];
        if (!entry) continue;
        if (!found[entry.term]) { found[entry.term] = entry; foundOrder.push(entry.term); }
        if (seen[entry.term]) continue;
        seen[entry.term] = true;
        hits.push({ start: m.index, end: m.index + m[0].length, entry: entry, text: m[0] });
      }
      if (!hits.length) return;
      var frag = document.createDocumentFragment();
      var cursor = 0;
      hits.forEach(function (h) {
        if (h.start > cursor) frag.appendChild(document.createTextNode(text.slice(cursor, h.start)));
        var span = document.createElement("span");
        span.className = "gloss-term";
        span.tabIndex = 0;
        span.textContent = h.text;
        span.dataset.glossTerm = h.entry.term;
        span.dataset.glossDef = h.entry.def;
        wire(span);
        frag.appendChild(span);
        cursor = h.end;
      });
      if (cursor < text.length) frag.appendChild(document.createTextNode(text.slice(cursor)));
      node.parentNode.replaceChild(frag, node);
    });

    // theme.js fires tc-view when the reader changes the page view
    var terms = root.querySelectorAll(".gloss-term");
    function syncView() {
      var stop = quiet() ? -1 : 0;
      for (var i = 0; i < terms.length; i++) terms[i].tabIndex = stop;
      hideTip();
    }
    if (quiet()) syncView();
    document.addEventListener("tc-view", syncView);

    buildKeyTerms(foundOrder, found);
  }

  // ---- "Key terms" block → opens the glossary modal --------------------------
  function buildKeyTerms(order, found) {
    if (!order.length) return;
    order.sort(function (a, b) { return a.toLowerCase().localeCompare(b.toLowerCase()); });
    buildModal(order, found);

    function keyTermsBlock() {
      var block = document.createElement("button");
      block.type = "button";
      block.className = "gloss-block";
      block.innerHTML =
        '<span class="gb-k">Glossary</span>' +
        '<span class="gb-t">Key terms on this page</span>' +
        '<span class="gb-n">' + order.length + ' term' + (order.length === 1 ? '' : 's') +
          ' · tap to define</span>';
      block.addEventListener("click", function () { openModal(); });
      return block;
    }

    // One block under the page menu and one inline before the sources. The menu is
    // hidden in narrow windows and in Focus view (D-0044), and can come and go after
    // load, so the stylesheet picks which of the two shows (.gloss-block-alt).
    var toc = document.querySelector(".toc");
    if (toc) toc.appendChild(keyTermsBlock());
    var inline = keyTermsBlock();
    inline.classList.add("gloss-block-inline");
    if (toc) inline.classList.add("gloss-block-alt");
    var src = document.querySelector(".reading-sources");
    if (src) src.parentNode.insertBefore(inline, src);
    else document.querySelector(".reading-col").appendChild(inline);
  }

  // Expose for tests / tooling (read-only).
  window.GLOSSARY = GLOSSARY;

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", run);
  } else {
    run();
  }
})();
