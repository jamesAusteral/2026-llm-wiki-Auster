# Wiki Index

This is the catalog of all pages in this wiki. It is organized by category.

**Total pages: 186** | **Last updated: 2026-06-10**

---


## Entities

> People, organizations, places, things — named things that exist in the world.

- [[awesome-sysy-repo.md]] — The **awesome-sysy** repository is a GitHub repository associated with the PKU compiler course. It c

- [[course-educg-net-entity.md]] — course.educg.net is the online judging platform used for the PKU compiler course. Students submit th

- [[eduxiji-gitlab-entity.md]] — eduxiji.gitlab.net is a GitLab-based code hosting platform used for the PKU compiler course. Student

- [[kira-cpp-entity.md]] — **kira-cpp** is a reference compiler for the PKU compiler course, implemented in C++. It compiles Sy

- [[kira-rs-entity.md]] — **kira-rs** is a reference compiler for the PKU compiler course, implemented in Rust. It compiles Sy

- [[maxxing.md]] — **MaxXing** is the author and maintainer of the documentation system (v2.0.0) for the compiler cours

- [[sysy-cargo-template.md]] — The `sysy-cargo-template` is a GitHub repository provided by the PKU Compiler Course (编译实践) as a pro

- [[sysy-cmake-template.md]] — The `sysy-cmake-template` is a GitHub repository provided by the PKU Compiler Course (编译实践) as a pro

- [[sysy-make-template.md]] — The `sysy-make-template` is a GitHub repository provided by the PKU Compiler Course (编译实践) as a proj


## Concepts

> Ideas, theories, frameworks, techniques — abstract things you think about.

- [[aggregate-constant-concept.md]] — An aggregate constant in Koopa IR represents a compile-time constant array value. It is used primari

- [[arithmetic-expression-grammar.md]] — The arithmetic expression grammar in SysY defines how arithmetic operators are parsed, including the

- [[arithmetic-ir-generation.md]] — This page describes how arithmetic expressions are translated to Koopa IR.

- [[arithmetic-operator-precedence.md]] — SysY defines a clear precedence hierarchy for arithmetic operators, encoded directly in the grammar.

- [[arithmetic-riscv-codegen.md]] — This page describes how arithmetic expressions are translated to RISC-V assembly.

- [[array-access-concept.md]] — Array access in SysY uses the `LVal` production to reference array elements.

- [[array-initializer-concept.md]] — Array initializers in SysY specify the initial values for array elements. They are used in both `Con

- [[array-parameter-concept.md]] — In SysY (and C), array parameters in function definitions have special semantics: they are actually 

- [[array-type-concept.md]] — In Koopa IR, an array type is represented as `[T, len]`, where `T` is the element type and `len` is 

- [[asking-questions-effectively-concept.md]] — **Asking Questions Effectively** is a set of guidelines for students in the PKU Compiler Course on h

- [[ast-design.md]] — Abstract Syntax Trees (ASTs) are a fundamental data structure in compilers that represent the syntac

- [[ast-generation-bison.md]] — This page describes how to generate an AST using Bison (GNU Bison) in a C++ compiler project.

- [[ast-generation-lalrpop.md]] — This page describes how to generate an AST using lalrpop in a Rust compiler project.

- [[autotest-concept.md]] — `autotest` is the automated testing script included in the `maxxing/compiler-dev` Docker image for t

- [[awesome-compiler-concept.md]] — The "Awesome Compiler" section of Lv9+ encourages students to recognize the capabilities of their co

- [[block-statement-concept.md]] — A **block statement** (or simply *block*) is a compound statement that groups zero or more declarati

- [[break-statement-concept.md]] — The **`break`** statement terminates the nearest enclosing loop (or switch) immediately. In SysY (Lv

- [[compile-time-constant-concept.md]] — A **compile-time constant** is a value that is known and fixed during the compilation process, befor

- [[compiler-backend.md]] — The backend of a compiler converts the IR into target-specific assembly code and performs machine-de

- [[compiler-frontend.md]] — The frontend of a compiler is responsible for analyzing the source code and producing an annotated A

- [[compiler-middle-end.md]] — The middle end of a compiler bridges the frontend and backend. It converts the AST into an Intermedi

- [[compiler-structure.md]] — A compiler transforms source code (e.g., SysY) into executable code (e.g., RISC-V assembly). The ove

- [[container.md]] — A **container** is a lightweight, standalone, and executable package of software that includes every

- [[continue-statement-concept.md]] — The **`continue`** statement skips the remainder of the current iteration of the nearest enclosing l

- [[dangling-else-concept.md]] — The dangling-else problem is an ambiguity in programming language grammars where an `if` statement w

- [[dangling-else-problem.md]] — The **dangling-else problem** is a classic ambiguity in the grammar of programming languages that al

- [[data-segment-concept.md]] — The data segment (`.data`) is a section in an ELF (Executable and Linkable Format) file that contain

- [[debugging-risc-v-programs-concept.md]] — This page describes the workflow for debugging RISC-V programs generated by a SysY compiler, using Q

- [[debugging-with-gdb-lldb.md]] — Debugging is essential for finding bugs in compiled programs. GDB (GNU Debugger) and LLDB (LLVM Debu

- [[docsify.md]] — Docsify is a **documentation site generator** used to host the online documentation for the [[pku-co

- [[ebnf-notation.md]] — Extended Backus-Naur Form (EBNF) is a notation for describing the syntax of programming languages. I

- [[flex-bison.md]] — Flex and Bison are tools for generating lexical analyzers (lexers) and syntax analyzers (parsers) re

- [[function-call-concept.md]] — A function call is an expression or statement that transfers control to a function definition, passi

- [[function-definition-concept.md]] — A function definition is a construct in programming languages that associates a name with a block of

- [[getarray-function-concept.md]] — **Declaration**: `int getarray(int[])`

- [[getch-function-concept.md]] — **Declaration**: `int getch()`

- [[getelemptr-instruction-concept.md]] — The `getelemptr` instruction performs pointer arithmetic on array pointers. It is used to compute th

- [[getint-function-concept.md]] — **Declaration**: `int getint()`

- [[getptr-instruction-concept.md]] — The `getptr` instruction is a Koopa IR instruction for pointer arithmetic. It is introduced to handl

- [[git-version-control.md]] — Git is a version control system (VCS) that tracks changes to code over time, enabling rollback, bran

- [[global-alloc-instruction-concept.md]] — The `global alloc` instruction in Koopa IR is used to allocate memory for global variables. It is si

- [[go-further-concept.md]] — **Status: Stub** — This page is a placeholder for future content.

- [[graph-coloring-register-allocation-concept.md]] — Graph coloring register allocation is a register allocation algorithm that maps the problem to graph

- [[image.md]] — An **image** is a lightweight, standalone, and executable package that includes everything needed to

- [[ir-generation-lv1.md]] — This page describes how to generate Koopa IR from an AST for the Lv1 stage of the PKU compiler cours

- [[koopa-ir-annotations-concept.md]] — Koopa IR supports a standardized annotation system for embedding metadata. Annotations are written a

- [[koopa-ir-concept.md]] — Koopa IR is a teaching-oriented intermediate representation (IR) designed for the Peking University 

- [[koopa-ir-control-flow-concept.md]] — Koopa IR provides two control flow instructions:

- [[koopa-ir-control-flow.md]] — Koopa IR provides two control transfer instructions for expressing branching and looping:

- [[koopa-ir-functions-concept.md]] — Koopa IR supports function definitions, declarations, calls, and returns.

- [[koopa-ir-memory-concept.md]] — Koopa IR provides three core memory instructions:

- [[koopa-ir-pointer-arithmetic-concept.md]] — Koopa IR provides two pointer arithmetic instructions:

- [[koopa-ir-ssa-extension-concept.md]] — Koopa IR supports an optional SSA (Static Single Assignment) form using **basic block arguments** in

- [[koopa-ir-symbols-concept.md]] — Koopa IR uses two kinds of symbols:

- [[koopa-ir-types-concept.md]] — Koopa IR is a strongly typed intermediate representation. The type system includes:

- [[koopa-ir.md]] — Koopa IR is an intermediate representation (IR) used in the compiler course. It is a key component o

- [[koopa-rust-crate.md]] — The `koopa` crate is a Rust library for parsing and processing Koopa IR. It provides a `Driver` stru

- [[la-pseudo-instruction-concept.md]] — The `la` (load address) pseudo-instruction in RISC-V assembly loads the address of a symbol (e.g., a

- [[lab-overview-concept.md]] — The lab for the PKU Compiler Course requires students to develop a compiler that translates the [[sy

- [[lalrpop.md]] — lalrpop is a LR/LALR parser generator for Rust. It generates both a lexer and a parser from a single

- [[leaf-function-concept.md]] — A leaf function is a function that does not call any other functions. In the call graph, leaf functi

- [[libkoopa-library.md]] — `libkoopa` is the C/C++ interface library for processing [[koopa-ir-concept.md|Koopa IR]]. It provid

- [[linear-scan-register-allocation-concept.md]] — Linear scan register allocation is a register allocation algorithm that scans the live ranges of var

- [[linux-basics.md]] — This page covers fundamental Linux shell commands and concepts needed for compiler course work.

- [[live-variable-analysis-concept.md]] — Live-variable analysis is a **data-flow analysis** algorithm used in compilers to determine the life

- [[lvalue-concept.md]] — An lvalue is an expression that refers to a memory location, allowing both reading and writing of it

- [[makefile-basics.md]] — Makefiles automate the build process for projects with multiple source files, enabling incremental c

- [[online-judging-system-concept.md]] — The online judging (OJ) system for the PKU compiler course is an automated evaluation platform that 

- [[optimization-concept.md]] — Compiler optimization is the process of transforming a program's representation (IR or target code) 

- [[performance-testing-concept.md]] — Performance testing in the compiler course is a method to measure the runtime performance of compile

- [[pku-compiler-course.md]] — The Peking University compiler course is a practical course that uses Koopa IR as its teaching inter

- [[problem-solving-attitude-concept.md]] — The **Problem-Solving Attitude** is a set of recommended behaviors and mindsets for students in the 

- [[putarray-function-concept.md]] — **Declaration**: `void putarray(int, int[])`

- [[putch-function-concept.md]] — **Declaration**: `void putch(int)`

- [[putint-function-concept.md]] — **Declaration**: `void putint(int)`

- [[raw-program-structure.md]] — The "raw program" is the in-memory representation of a Koopa IR program, as produced by the `libkoop

- [[register-allocation-concept.md]] — Register allocation is the process of mapping program variables to CPU registers instead of memory, 

- [[risc-v-assembly-basics.md]] — This page covers the fundamental RISC-V assembly concepts needed for generating code from a compiler

- [[risc-v-assembly-output.md]] — This page documents the structure and conventions for RISC-V assembly output generated by the compil

- [[risc-v-branch-instructions.md]] — RISC-V provides several instructions for branching and jumping. For translating Koopa IR's control f

- [[risc-v-calling-convention.md]] — The RISC-V calling convention (ABI) defines how functions interact, including parameter passing, reg

- [[risc-v-comparison-instructions.md]] — This page documents the comparison instructions available in RISC-V for implementing relational and 

- [[risc-v-instructions-reference.md]] — This page provides a quick reference for RISC-V instructions commonly used in compiler development p

- [[risc-v-isa.md]] — RISC-V is an open standard instruction set architecture (ISA) based on established reduced instructi

- [[risc-v-stack-frame.md]] — The stack frame is the memory region allocated for a function's local data on the stack.

- [[scope-concept.md]] — A **scope** is a region of a program where a binding (such as a variable or constant declaration) is

- [[shadowing-concept.md]] — **Shadowing** (also called *name hiding*) occurs when a declaration in an inner scope uses the same 

- [[short-circuit-evaluation-concept.md]] — **Short-circuit evaluation** is a semantics of logical operators `||` (OR) and `&&` (AND) where the 

- [[side-effect-concept.md]] — A **side effect** in programming languages is any observable change to the program's state or intera

- [[ssa-form-concept.md]] — SSA (Static Single Assignment) form is a property of an intermediate representation (IR) where each 

- [[stack-frame-concept.md]] — A stack frame is a region of memory on the call stack allocated for a function's local variables, sa

- [[starttime-function-concept.md]] — **Declaration**: `void starttime()`

- [[stoptime-function-concept.md]] — **Declaration**: `void stoptime()`

- [[symbol-table-concept.md]] — A **symbol table** is a data structure used by a compiler during semantic analysis to store informat

- [[sysy-comparison-and-logical-expressions.md]] — This page documents the comparison and logical expression extensions to the SysY language, introduce

- [[sysy-constants-and-variables-lv4.md]] — This page documents the **Lv4** extension to the SysY language, which introduces **constant and vari

- [[sysy-expression-grammar.md]] — The SysY expression grammar defines the syntax for all expressions in the language. It is specified 

- [[sysy-expressions-lv3.md]] — Lv3 of the SysY compiler adds support for complex expressions, including unary and binary operators.

- [[sysy-functions-and-globals-lv8.md]] — Lv8 of the PKU Compiler Course extends the SysY language with **function definitions** (including Sy

- [[sysy-grammar-full.md]] — The SysY language grammar is defined using Extended Backus-Naur Form (EBNF) notation. The start symb

- [[sysy-grammar-lv6.md]] — This page documents the complete SysY grammar as specified for Lv6, which includes the `if/else` sta

- [[sysy-language.md]] — SysY is a **simplified version of the C programming language** used as the source language for the [

- [[sysy-lexical-specification-full.md]] — This page documents the complete lexical rules for SysY tokens, as defined in the language specifica

- [[sysy-lexical-specification.md]] — This page documents the lexical (token-level) specification of the SysY programming language, as def

- [[sysy-library-functions.md]] — SysY provides a set of **library functions** that can be used without declaration. These include I/O

- [[sysy-multidimensional-arrays-lv9-2.md]] — This page covers the SysY language's support for multidimensional arrays, building on the one-dimens

- [[sysy-runtime-library.md]] — The SysY runtime library provides I/O and timing functions for SysY programs. Since SysY lacks `incl

- [[sysy-semantic-constraints.md]] — The SysY grammar defines a superset of valid programs. Semantic constraints further restrict the lan

- [[target-code-generation-c-cpp.md]] — This page documents the C/C++ approach to generating RISC-V assembly from Koopa IR, as described in 

- [[target-code-generation-rust.md]] — This page documents the Rust approach to generating RISC-V assembly from Koopa IR, as described in t

- [[test-case-structure-concept.md]] — In the PKU compiler course, test cases are used by the `autotest` script to verify the correctness o

- [[turing-completeness-concept.md]] — **Turing completeness** is a property of a system of data-manipulation rules (such as a programming 

- [[unary-expressions-lv3-1.md]] — This page documents the implementation of unary expressions (`+`, `-`, `!`) in the SysY compiler, as

- [[undefined-behavior.md]] — Undefined behavior (UB) refers to program behavior that is not defined by the language specification

- [[while-loop-concept.md]] — A **while loop** is a control flow construct that repeatedly executes a block of code as long as a g

- [[while-loop-ir-generation.md]] — The `while` loop in SysY is compiled to Koopa IR using a three-block structure: an entry block, a lo

- [[zeroinit-concept.md]] — `zeroinit` is a generic zero initializer in Koopa IR used to initialize global memory allocations to


## Sources

> Summaries of ingested source documents.

- [[README.md (Source Summary).md]] — This source document describes **Lv8** of the PKU Compiler Course, which adds **functions** (includi

- [[arithmetic-risc-v-codegen.md]] — RISC-V comparison instructions are also relevant to arithmetic code generation. See [[risc-v-compari

- [[array-param-source.md]] — This source document covers the implementation of array parameters in SysY functions, part of Lv9.3 

- [[awesome-compiler-source.md]] — This source document, titled "Lv9+.1. 你的编译器超强的" (Your Compiler is Super Powerful), is a motivational

- [[break-and-continue-source.md]] — This document describes the implementation of `break` and `continue` statements in SysY (Lv7.2).

- [[code-gen-source.md]] — This source document is part of the PKU Compiler Course (Lv2.2) and covers the process of generating

- [[comparison-and-logical-expressions-source.md]] — This source document covers the addition of comparison and logical operators to the SysY language in

- [[course-table-of-contents-source.md]] — This source document is the table of contents for the PKU Compiler Course lab manual. It lists all c

- [[docker.md]] — This is a summary of the source document `docker.md`, which is a tutorial on using Docker for the PK

- [[examples-source.md]] — This source document introduces two reference compilers for the PKU compiler course: kira-rs (Rust, 

- [[experimental-environment-source.md]] — **Source:** `raw/environment.md`

- [[facing-problems-source.md]] — This source document is a guide from the PKU Compiler Course on how to approach problem-solving and 

- [[go-further-source.md]] — **Source:** `go-further.md`

- [[implementing-lv5-1.md]] — This page summarizes the implementation guide for Lv5.1 of the SysY compiler course, which adds stat

- [[koopa-ir-alloc-load-store.md]] — These three instructions enable mutable variables in Koopa IR, which is otherwise a single-assignmen

- [[koopa-ir-source.md]] — This document is the authoritative specification for the Koopa Intermediate Representation (IR) used

- [[lab-description-source.md]] — **Source:** `lab.md`

- [[language.md]] — This source document, titled "Lv0.4 选择你的编程语言" (Choose Your Programming Language), is part of the PKU

- [[lexer-parser-source.md]] — This source document is part of the PKU Compiler Course (Lv1.2). It introduces the first step in bui

- [[lv2-target-code-generation.md]] — This page describes Lv2 of the PKU compiler course, which extends Lv1 by adding target code generati

- [[lv9plus-reincarnation-source.md]] — This is a summary of the source document `README.md` (the Lv9+ introductory chapter).

- [[online-judging-system-source.md]] — This source document describes the online judging (OJ) system used for the PKU compiler course. It p

- [[opt-source.md]] — This source document is part of the PKU Compiler Course (Lv9+.3) and provides an introduction to com

- [[parsing-main-source.md]] — This source document is part of the PKU Compiler Course (Lv1.3). It explains how to design and gener

- [[performance-testing-source.md]] — This source document describes the performance testing workflow for the compiler course project at L

- [[prerequisites-source.md]] — This source document provides a foundational guide to the tools and workflows required for the compi

- [[processing-koopa-ir-source.md]] — This source document is a guide for compiler developers on how to process Koopa IR in memory after g

- [[readme-source-summary.md]] — This is the introductory README for the PKU Compiler Course (编译原理课程实践). It explains the historical d

- [[readme.md]] — This is a summary of the source document `README.md`, which is the introductory chapter "Lv0. 环境配置" 

- [[references-source.md]] — This source document is a bibliography for the [[pku-compiler-course.md|PKU Compiler Course]] online

- [[reg-alloc-source.md]] — This source document is a chapter from the PKU compiler course (Lv9+.2) that provides a comprehensiv

- [[risc-v-source.md]] — This is a summary of the source document `riscv.md`.

- [[riscv-insts-source.md]] — This source document provides a concise reference for RISC-V instructions relevant to compiler devel

- [[short-circuit.md]] — This source document describes the implementation of short-circuit evaluation for logical operators 

- [[ssa-form-source.md]] — This source document provides a comprehensive introduction to Static Single Assignment (SSA) form in

- [[structure-source.md]] — This source document provides an overview of compiler architecture, specifically tailored to the PKU

- [[sysy-arithmetic-expressions-lv3.md]] — This source document covers the SysY language's arithmetic expression support at level Lv3.2. It spe

- [[sysy-array-lv9-1.md]] — This page summarizes the source document for Lv9.1 of the PKU Compiler Course, which introduces one-

- [[sysy-arrays-lv9.md]] — This page summarizes the array-related specifications from the SysY compiler course Lv9 chapter. Arr

- [[sysy-constants-and-variables-source.md]] — This is a summary of the source document `README.md`, which specifies **Lv4** of the PKU Compiler Co

- [[sysy-constants-lv4-1-source.md]] — This document summarizes the source file `const.md`, which describes the Lv4.1 extension to the SysY

- [[sysy-function-definition-and-call-lv8.md]] — This source document covers the introduction of function definitions and calls in the SysY compiler 

- [[sysy-globals-lv8-3.md]] — This source document describes the implementation of global variables and constants in SysY at level

- [[sysy-grammar-compunit-funcdef.md]] — This page documents the grammar rules for the SysY language subset used in Lv1 of the PKU Compiler C

- [[sysy-if-statement-lv6.md]] — This page summarizes the source document `if-else.md`, which describes the implementation of `if/els

- [[sysy-library-functions-lv8-2.md]] — This page summarizes the implementation details for SysY library functions as described in the Lv8.2

- [[sysy-lv1-main-function.md]] — This page documents the first level (Lv1) of the SysY compiler implementation, as described in the P

- [[sysy-runtime-library-source.md]] — **Source**: `raw/sysy-runtime.md`

- [[sysy-spec-source.md]] — This document is the authoritative specification of the SysY programming language used in the PKU co

- [[sysy-statement-blocks-and-scopes-lv5.md]] — This page summarizes the Lv5 extension of the SysY compiler course, which adds statement blocks and 

- [[sysy-variables-and-assignment-lv4-2.md]] — This source document covers the implementation of variables and assignment statements in the SysY co

- [[sysy-while-statement-lv7.md]] — This page summarizes the SysY `while` loop specification as defined in Lv7 of the PKU compiler cours

- [[testing-lv5-2.md]] — This page summarizes the testing instructions for Lv5.2 of the PKU Compiler Course, which covers blo

- [[testing-lv6-3.md]] — This page summarizes the testing instructions for the Lv6.3 stage of the PKU Compiler Course, which 

- [[testing-lv7-3-source.md]] — This source document provides testing instructions for Lv7.3 of the PKU compiler course, which cover

- [[testing-lv8-4-source.md]] — This is a source summary of the document `testing.md` (Lv8.4).

- [[testing-lv9-4-source.md]] — This source document provides testing instructions for the completed SysY compiler at Level 9.4, whi

- [[testing-source.md]] — This page summarizes the source document `testing.md` from the PKU Compiler Course.

- [[unary-exprs-source.md]] — This is a summary of the source document `unary-exprs.md`, which covers Lv3.1 of the PKU compiler co

- [[why-study-compilers-source.md]] — **Source file:** `raw/why.md`


## Topics

> Broader overviews that synthesize across entities and concepts.


*(No topics pages yet)*


## Comparisons

> Side-by-side analysis generated from queries.


*(No comparisons pages yet)*
