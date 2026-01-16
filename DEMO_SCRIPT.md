# 🎬 DataStage to DBT Converter - Voice Over Demo Script

## Duration: ~3-4 minutes

---

## 🎤 INTRO (0:00 - 0:20)

> "Welcome to the **DataStage to DBT Converter** - a powerful tool that transforms your IBM DataStage jobs into modern DBT models with just a few clicks.
>
> Whether you're migrating legacy ETL pipelines or modernizing your data stack, this application makes the conversion process fast, accurate, and intelligent."

---

## 🎤 MAIN INTERFACE OVERVIEW (0:20 - 0:45)

> "Let's take a look at the main interface. On the left sidebar, you'll see configuration options including:
>
> - **Conversion Mode** - Choose between Rule-Based for fast pattern matching, or AI Agent for smarter, context-aware conversions
> - **Target Schema** - Set your PostgreSQL schema
> - **Materialization** - Select how DBT should materialize your models - as tables, views, or incremental models
>
> The main area has two tabs: **Single Conversion** for individual files, and **Triple Comparison** for side-by-side analysis."

---

## 🎤 SINGLE CONVERSION DEMO (0:45 - 1:30)

> "Let's start with a **Single Conversion**. 
>
> I'll upload a DataStage DSX file - this is a sample customer transformation job. You can also check the 'Use sample' option for a quick demo.
>
> Now I'll click **Convert to DBT**...
>
> *[Wait for conversion]*
>
> And there it is! The tool has:
> - Parsed the DataStage job structure
> - Identified all stages and data flows  
> - Generated a clean DBT model with Jinja templating
> - Created a schema.yml for documentation
>
> Notice the SQL includes proper `config()` blocks, `source()` references, and well-structured CTEs. You can download individual files or grab everything as a ZIP package."

---

## 🎤 AI AGENT MODE (1:30 - 2:15)

> "Now let's switch to **AI Agent mode** in the sidebar.
>
> This mode uses a multi-agent pipeline with four specialized AI agents:
> 1. **Analyzer** - Understands the DataStage job structure
> 2. **Architect** - Designs the optimal DBT model architecture
> 3. **Generator** - Creates the SQL with proper translations
> 4. **Validator** - Reviews and optimizes the output
>
> I'll select **GPT-4o** from the model dropdown and convert the same file...
>
> *[Watch progress animation]*
>
> The AI Agent adds comprehensive inline comments, translates DataStage expressions like `Upcase()` to `UPPER()`, and preserves JOIN types accurately. It even extracts the target schema from the DSX file automatically."

---

## 🎤 TRIPLE COMPARISON MODE (2:15 - 3:15)

> "Here's where it gets really interesting - the **Triple Comparison Mode**.
>
> This tab lets you compare all three conversion methods side-by-side:
> - **Rule-Based** - Fast and deterministic
> - **GPT-4o** - OpenAI's powerful model
> - **Llama 4 Scout** - Meta's open-source alternative
>
> I'll upload a file and click **Run All Three & Compare**...
>
> *[Wait for all conversions]*
>
> Now you can see:
> - All three SQL outputs displayed side-by-side
> - Metrics for each: line count, Jinja usage, CTEs, and comments
> - A comparison analysis table showing feature differences
> - Individual download buttons for each output
>
> This is perfect for evaluating which approach works best for your specific use case, or for validating AI outputs against the rule-based baseline."

---

## 🎤 KEY FEATURES RECAP (3:15 - 3:45)

> "Let's recap the key features:
>
> ✅ **Multiple conversion modes** - Rule-Based for speed, AI for intelligence  
> ✅ **Expression translation** - Automatically converts DataStage functions to PostgreSQL  
> ✅ **Schema extraction** - Pulls target schema directly from the DSX file  
> ✅ **JOIN preservation** - Never loses data by changing LEFT to INNER JOINs  
> ✅ **Comprehensive documentation** - Inline comments and header blocks  
> ✅ **Triple comparison** - Evaluate multiple AI models side-by-side  
> ✅ **Easy download** - Individual files or complete ZIP packages"

---

## 🎤 CLOSING (3:45 - 4:00)

> "The DataStage to DBT Converter streamlines your migration journey from legacy ETL to modern analytics engineering.
>
> Try it today with your own DSX files, or use the built-in samples to explore its capabilities.
>
> Thank you for watching!"

---

## 📝 SCREEN RECORDING NOTES

### Suggested Screen Flow:
1. Start on main page with Single Conversion tab
2. Show sidebar configuration options
3. Demo Rule-Based conversion with sample file
4. Switch to AI Agent mode in sidebar
5. Run AI conversion, show progress animation
6. Switch to Triple Comparison tab
7. Run all three conversions
8. Scroll through comparison results
9. Show download options
10. End on main logo/title

### Visual Highlights to Capture:
- [ ] Progress bar animation during AI conversion
- [ ] Side-by-side SQL output columns
- [ ] Comparison analysis table
- [ ] Download buttons and ZIP option
- [ ] Agent conversation log (expandable)

### Background Music Suggestion:
- Upbeat, tech-inspired instrumental
- ~120 BPM for energy
- Fade during key explanations

---

## 🎥 ALTERNATIVE: SHORT 60-SECOND VERSION

> "DataStage to DBT Converter - transform legacy ETL jobs to modern DBT models instantly.
>
> Upload your DSX file, choose Rule-Based for speed or AI Agent for smart conversions.
>
> The tool translates expressions, preserves JOIN types, and generates documented SQL.
>
> Use Triple Comparison to evaluate GPT-4o and Llama 4 side-by-side.
>
> Download individual files or grab everything as a ZIP.
>
> Modernize your data stack today!"

---

*Script created for DS_TO_DBT_APP demo - January 2026*
