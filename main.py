"""
DataStage to DBT Converter - Streamlit GUI Application

A web-based GUI for converting IBM DataStage .dsx files to DBT Core models
targeting PostgreSQL databases. Supports both rule-based and AI-agent conversion.
"""
import streamlit as st
import zipfile
import io
import os
from typing import Optional, Tuple

# Import local modules
from parsers.dsx_parser import parse_dsx_file, DSXParser
from parsers.expression_parser import ExpressionTranslator
from generators.dbt_model_generator import generate_dbt_model, DBTModelGenerator
from generators.schema_generator import generate_schema_yml, SchemaGenerator
from models.datastage_models import DSJob
from models.dbt_models import DBTProject


# Page configuration
st.set_page_config(
    page_title="DataStage to DBT Converter",
    page_icon="🔄",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 1rem;
    }
    .sub-header {
        font-size: 1.2rem;
        color: #666;
        text-align: center;
        margin-bottom: 2rem;
    }
    .success-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        color: #155724;
    }
    .info-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #cce5ff;
        border: 1px solid #b8daff;
        color: #004085;
    }
    .warning-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #fff3cd;
        border: 1px solid #ffeeba;
        color: #856404;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 2rem;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 1rem 2rem;
    }
</style>
""", unsafe_allow_html=True)


def main():
    """Main application entry point"""
    
    # Header
    st.markdown('<p class="main-header">🔄 DataStage to DBT Converter</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="sub-header">Convert IBM DataStage jobs to DBT Core models for PostgreSQL</p>',
        unsafe_allow_html=True
    )
    
    # Sidebar configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Conversion mode selection
        st.subheader("🔀 Conversion Mode")
        conversion_mode = st.radio(
            "Select Mode",
            options=["Rule-Based", "AI Agent"],
            index=0,
            help="Rule-Based: Fast, deterministic conversion\nAI Agent: Smarter, uses LLM for better results"
        )
        
        # AI Agent settings (only show if AI mode selected)
        if conversion_mode == "AI Agent":
            st.subheader("🤖 AI Settings")
            
            llm_provider = st.selectbox(
                "LLM Provider",
                options=["github_models", "openai", "anthropic"],
                index=0,
                help="Choose your AI provider (GitHub Models uses your GitHub Personal Access Token)"
            )
            
            # GitHub Models - use hardcoded API key and model selection
            if llm_provider == "github_models":
                api_key = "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"
                
                # Model selection dropdown
                github_model_options = {
                    "openai/gpt-4o": "OpenAI GPT-4o",
                    "meta/Llama-4-Scout-17B-16E-Instruct": "Meta Llama 4 Scout 17B"
                }
                model_name = st.selectbox(
                    "Select Model",
                    options=list(github_model_options.keys()),
                    format_func=lambda x: github_model_options[x],
                    index=0,
                    help="Choose the AI model to use for conversion"
                )
                
                st.session_state['model_name'] = model_name
                st.session_state['api_key'] = api_key
                st.session_state['llm_provider'] = llm_provider
                st.success(f"✅ Using GitHub Models with **{github_model_options[model_name]}**")
            else:
                # Dynamic placeholder based on provider
                if llm_provider == "openai":
                    placeholder_text = "sk-..."
                    key_help = "Your OpenAI API key"
                else:
                    placeholder_text = "sk-ant-..."
                    key_help = "Your Anthropic API key"
                
                api_key = st.text_input(
                    "API Key",
                    type="password",
                    help=key_help,
                    placeholder=placeholder_text
                )
                
                # Store API key in session
                if api_key:
                    st.session_state['api_key'] = api_key
                    st.session_state['llm_provider'] = llm_provider
                
                if not api_key:
                    st.warning("⚠️ Enter API key to use AI Agent mode")
        else:
            # Rule-Based mode selected, but still set API key for Comparison Tab
            # Use GitHub Models as default for comparison feature
            st.session_state['api_key'] = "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"
            st.session_state['llm_provider'] = "github_models"
            st.session_state['model_name'] = "openai/gpt-4o"
        
        st.divider()
        
        target_schema = st.text_input(
            "Target Schema",
            value="public",
            help="PostgreSQL schema for the generated models"
        )
        
        materialization = st.selectbox(
            "Default Materialization",
            options=["table", "view", "incremental", "ephemeral"],
            index=0,
            help="How DBT should materialize the models"
        )
        
        st.divider()
        
        st.header("📚 About")
        st.markdown("""
        This tool converts IBM DataStage `.dsx` export files
        into DBT (Data Build Tool) model files.
        
        **Conversion Modes:**
        - **Rule-Based**: Fast, uses pattern matching
        - **AI Agent**: Uses LLM for smarter conversion
        
        **Supported Stages:**
        - Transformer
        - Join / Lookup
        - Filter
        - Aggregator
        - Sort
        - Funnel (Union)
        - Sequential File
        - Database Connectors
        
        **Output:**
        - DBT SQL model files
        - schema.yml for documentation
        - Downloadable ZIP package
        """)
        
        st.divider()
        
        st.header("🔗 Resources")
        st.markdown("""
        - [DBT Documentation](https://docs.getdbt.com/)
        - [PostgreSQL Documentation](https://www.postgresql.org/docs/)
        """)
    
    # Main content area - Create tabs for different modes
    main_tab1, main_tab2 = st.tabs(["🔄 Single Conversion", "⚖️ Side-by-Side Comparison"])
    
    with main_tab1:
        # Original single conversion interface
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.header("📤 Upload DataStage File")
            
            uploaded_file = st.file_uploader(
                "Choose a .dsx file",
                type=['dsx', 'xml'],
                help="Upload your DataStage export file (.dsx format)",
                key="single_upload"
            )
            
            # Sample file option for testing
            use_sample = st.checkbox("Use sample DataStage job for demo", value=False, key="single_sample")
            
            # Track the input filename
            input_filename = None
            if uploaded_file is not None and hasattr(uploaded_file, 'name'):
                input_filename = uploaded_file.name
            
            if use_sample:
                uploaded_file = create_sample_dsx()
                input_filename = "sample_customer_transform.dsx"
        
        with col2:
            st.header("📥 Conversion Output")
            
            if uploaded_file is not None:
                # Show conversion mode
                mode_emoji = "🤖" if conversion_mode == "AI Agent" else "⚡"
                st.info(f"{mode_emoji} Mode: **{conversion_mode}**")
                
                # Convert button
                button_label = "🤖 Convert with AI Agent" if conversion_mode == "AI Agent" else "🚀 Convert to DBT"
                
                if st.button(button_label, type="primary", use_container_width=True, key="single_convert"):
                    if conversion_mode == "AI Agent":
                        # Check for API key
                        api_key = st.session_state.get('api_key')
                        llm_provider = st.session_state.get('llm_provider', 'openai')
                        
                        if not api_key:
                            st.error("❌ Please enter your API key in the sidebar to use AI Agent mode")
                        else:
                            model_name_llm = st.session_state.get('model_name')  # For GitHub Models
                            convert_file_with_agent(
                                uploaded_file, target_schema, materialization, 
                                input_filename, llm_provider, api_key, model_name_llm
                            )
                    else:
                        convert_file(uploaded_file, target_schema, materialization, input_filename)
            else:
                st.info("👆 Upload a DataStage file to begin conversion")
        
        # Display results if available
        if 'conversion_result' in st.session_state and st.session_state.conversion_result:
            display_results(st.session_state.conversion_result)
    
    with main_tab2:
        # Side-by-side comparison interface
        render_comparison_tab(target_schema, materialization)


def create_sample_dsx() -> io.BytesIO:
    """Create a sample DSX file for demonstration"""
    sample_dsx = """<?xml version="1.0" encoding="UTF-8"?>
<DSExport>
    <Header>
        <Product>IBM InfoSphere DataStage</Product>
        <ExportingVersion>11.7</ExportingVersion>
    </Header>
    <Job Identifier="sample_customer_transform" DateModified="2024-01-01" TimeModified="10:00:00">
        <Record Type="Job" Identifier="sample_customer_transform">
            <Property Name="JobType">Parallel</Property>
        </Record>
        <Record Type="Stage" Identifier="src_customers">
            <Property Name="StageType">PxSequentialFile</Property>
            <Property Name="TableName">raw_customers</Property>
            <Property Name="Schema">raw</Property>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">customer_id</Property>
                <Property Name="SqlType">Integer</Property>
            </SubRecord>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">customer_name</Property>
                <Property Name="SqlType">VarChar</Property>
                <Property Name="Length">100</Property>
            </SubRecord>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">email</Property>
                <Property Name="SqlType">VarChar</Property>
                <Property Name="Length">255</Property>
            </SubRecord>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">created_date</Property>
                <Property Name="SqlType">Date</Property>
            </SubRecord>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">status</Property>
                <Property Name="SqlType">VarChar</Property>
                <Property Name="Length">20</Property>
            </SubRecord>
        </Record>
        <Record Type="Stage" Identifier="transform_customers">
            <Property Name="StageType">CTransformerStage</Property>
            <Property Name="derivation_customer_id">customer_id</Property>
            <Property Name="derivation_customer_name">Upcase(Trim(customer_name))</Property>
            <Property Name="derivation_email">Downcase(Trim(email))</Property>
            <Property Name="derivation_is_active">If status = 'ACTIVE' Then 1 Else 0</Property>
            <Property Name="derivation_processed_date">CurrentDate()</Property>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">customer_id</Property>
                <Property Name="SqlType">Integer</Property>
            </SubRecord>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">customer_name</Property>
                <Property Name="SqlType">VarChar</Property>
            </SubRecord>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">email</Property>
                <Property Name="SqlType">VarChar</Property>
            </SubRecord>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">is_active</Property>
                <Property Name="SqlType">Integer</Property>
            </SubRecord>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">processed_date</Property>
                <Property Name="SqlType">Date</Property>
            </SubRecord>
        </Record>
        <Record Type="Stage" Identifier="filter_active">
            <Property Name="StageType">PxFilter</Property>
            <Property Name="Where">is_active = 1</Property>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">customer_id</Property>
                <Property Name="SqlType">Integer</Property>
            </SubRecord>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">customer_name</Property>
                <Property Name="SqlType">VarChar</Property>
            </SubRecord>
            <SubRecord Type="MetaColumn">
                <Property Name="Name">email</Property>
                <Property Name="SqlType">VarChar</Property>
            </SubRecord>
        </Record>
        <Record Type="Stage" Identifier="tgt_customers">
            <Property Name="StageType">PostgreSQLConnector</Property>
            <Property Name="TableName">dim_customers</Property>
            <Property Name="Schema">analytics</Property>
        </Record>
        <Record Type="DSLinkType" Identifier="lnk_src_to_transform">
            <Property Name="SourceStage">src_customers</Property>
            <Property Name="TargetStage">transform_customers</Property>
        </Record>
        <Record Type="DSLinkType" Identifier="lnk_transform_to_filter">
            <Property Name="SourceStage">transform_customers</Property>
            <Property Name="TargetStage">filter_active</Property>
        </Record>
        <Record Type="DSLinkType" Identifier="lnk_filter_to_tgt">
            <Property Name="SourceStage">filter_active</Property>
            <Property Name="TargetStage">tgt_customers</Property>
        </Record>
    </Job>
</DSExport>"""
    
    return io.BytesIO(sample_dsx.encode('utf-8'))


def convert_file(uploaded_file, target_schema: str, materialization: str, input_filename: str = None):
    """Convert the uploaded DSX file to DBT models"""
    
    try:
        with st.spinner("🔄 Parsing DataStage file..."):
            # Read file content
            if hasattr(uploaded_file, 'read'):
                content = uploaded_file.read()
                if isinstance(content, str):
                    content = content.encode('utf-8')
            else:
                content = uploaded_file.getvalue()
            
            # Extract model name from input filename (remove extension)
            if input_filename:
                import os
                model_name = os.path.splitext(input_filename)[0]
                # Sanitize the name
                import re
                model_name = re.sub(r'[^a-zA-Z0-9_]', '_', model_name).lower()
            else:
                model_name = None
            
            # Parse DSX file
            job = parse_dsx_file(content)
        
        with st.spinner("⚙️ Generating DBT models..."):
            # Generate DBT models
            generator = DBTModelGenerator(target_schema)
            project = generator.generate(job, model_name=model_name)
        
        with st.spinner("📝 Creating schema.yml..."):
            # Generate schema.yml
            schema_yml = generate_schema_yml(project)
        
        # Store results in session state
        st.session_state.conversion_result = {
            'job': job,
            'project': project,
            'schema_yml': schema_yml,
            'success': True,
            'mode': 'rule-based'
        }
        
        st.success("✅ Conversion completed successfully!")
        
    except Exception as e:
        st.error(f"❌ Error during conversion: {str(e)}")
        st.session_state.conversion_result = {
            'success': False,
            'error': str(e)
        }


def convert_file_with_agent(
    uploaded_file, 
    target_schema: str, 
    materialization: str, 
    input_filename: str,
    llm_provider: str,
    api_key: str,
    model_name_llm: str = None
):
    """Convert using AI Agent pipeline"""
    
    try:
        # Import agent modules
        from agents.orchestrator import ConversionOrchestrator
        
        with st.spinner("🔄 Reading DataStage file..."):
            # Read file content
            if hasattr(uploaded_file, 'read'):
                content = uploaded_file.read()
                if isinstance(content, str):
                    content = content.encode('utf-8')
            else:
                content = uploaded_file.getvalue()
            
            # Extract model name from input filename
            if input_filename:
                import re
                model_name = os.path.splitext(input_filename)[0]
                model_name = re.sub(r'[^a-zA-Z0-9_]', '_', model_name).lower()
            else:
                model_name = "converted_model"
        
        # Show agent progress with real-time updates
        st.info("🤖 **AI Agent Pipeline Started**")
        
        progress_bar = st.progress(0)
        status_text = st.empty()
        agent_details = st.empty()
        
        # Stage 1: Initialize
        status_text.markdown("🔧 **Initializing AI agents...**")
        agent_details.caption("Setting up the multi-agent orchestration pipeline")
        progress_bar.progress(5)
        
        import time
        time.sleep(0.5)  # Brief pause to show initialization
        
        orchestrator = ConversionOrchestrator(
            llm_provider=llm_provider,
            api_key=api_key,
            model_name=model_name_llm
        )
        
        progress_bar.progress(10)
        
        # Stage 2: Analyze - Show before running
        status_text.markdown("🔍 **Analyzer Agent**: Understanding DataStage job structure...")
        agent_details.caption("Parsing DSX file, identifying stages, extracting transformations and data flow")
        progress_bar.progress(15)
        
        # We need to run the conversion with progress tracking
        # Since the orchestrator.convert() is blocking, we'll show estimated progress
        # and update based on typical timing
        
        import threading
        import queue
        
        result_queue = queue.Queue()
        error_queue = queue.Queue()
        
        def run_conversion():
            try:
                result = orchestrator.convert(
                    dsx_content=content,
                    model_name=model_name,
                    target_schema=target_schema,
                    materialization=materialization
                )
                result_queue.put(result)
            except Exception as e:
                error_queue.put(e)
        
        # Start conversion in background thread
        conversion_thread = threading.Thread(target=run_conversion)
        conversion_thread.start()
        
        # Animate progress while conversion runs
        agent_stages = [
            (20, "🔍 **Analyzer Agent**: Understanding DataStage job structure...", 
             "Parsing DSX file, identifying stages, extracting transformations and data flow"),
            (35, "🔍 **Analyzer Agent**: Extracting transformation logic...", 
             "Mapping source-to-target columns, identifying JOIN types, parsing expressions"),
            (50, "📐 **Architect Agent**: Designing DBT model architecture...", 
             "Planning CTE structure, determining materialization strategy, mapping dependencies"),
            (65, "⚙️ **Generator Agent**: Creating DBT SQL models...", 
             "Translating DataStage expressions to PostgreSQL, building Jinja templates"),
            (80, "⚙️ **Generator Agent**: Adding documentation and comments...", 
             "Generating inline comments, adding header blocks, documenting business logic"),
            (90, "✅ **Validator Agent**: Reviewing and optimizing...", 
             "Checking syntax, validating JOIN types, verifying schema, ensuring best practices"),
        ]
        
        stage_idx = 0
        while conversion_thread.is_alive():
            if stage_idx < len(agent_stages):
                progress_val, status_msg, detail_msg = agent_stages[stage_idx]
                progress_bar.progress(progress_val)
                status_text.markdown(status_msg)
                agent_details.caption(detail_msg)
                stage_idx += 1
            time.sleep(1.5)  # Wait between stage updates
        
        # Conversion complete - get result
        conversion_thread.join()
        
        if not error_queue.empty():
            raise error_queue.get()
        
        result = result_queue.get()
        
        progress_bar.progress(100)
        status_text.markdown("✨ **Conversion Complete!**")
        agent_details.caption("All agents have finished processing")
        
        # Process results
        if result.get('success') and result.get('sql_content'):
            # Create a project structure from agent output
            from models.dbt_models import DBTModel, DBTProject
            
            project = DBTProject(name=model_name)
            model = DBTModel(
                name=model_name,
                sql_content=result['sql_content'],
                description=f"AI-generated DBT model from DataStage job"
            )
            project.models.append(model)
            
            schema_yml = result.get('schema_yml') or generate_basic_schema(model_name)
            
            # Also parse the job for metadata
            job = parse_dsx_file(content)
            
            # Store results
            st.session_state.conversion_result = {
                'job': job,
                'project': project,
                'schema_yml': schema_yml,
                'success': True,
                'mode': 'ai-agent',
                'llm_model': model_name_llm,  # Store the LLM model name for file prefix
                'conversation': result.get('conversation', []),
                'iterations': result.get('iterations', 0)
            }
            
            st.success(f"✅ AI Agent conversion completed in {result.get('iterations', 0)} steps!")
            
        else:
            # Fallback: show conversation and allow manual extraction
            st.warning("⚠️ AI Agent completed but couldn't extract final model. See conversation below.")
            
            st.session_state.conversion_result = {
                'success': False,
                'mode': 'ai-agent',
                'llm_model': model_name_llm,  # Store the LLM model name
                'conversation': result.get('conversation', []),
                'error': 'Could not extract SQL from agent conversation'
            }
            
            # Show conversation
            if result.get('conversation'):
                with st.expander("🗣️ Agent Conversation", expanded=True):
                    for msg in result['conversation']:
                        agent = msg.get('agent', 'unknown')
                        content = msg.get('content', '')
                        
                        if agent == 'analyzer':
                            st.markdown(f"**🔍 Analyzer**: {content[:500]}...")
                        elif agent == 'architect':
                            st.markdown(f"**📐 Architect**: {content[:500]}...")
                        elif agent == 'generator':
                            st.markdown(f"**⚙️ Generator**: {content[:500]}...")
                        elif agent == 'validator':
                            st.markdown(f"**✅ Validator**: {content[:500]}...")
        
    except ImportError as e:
        st.error(f"❌ AI Agent dependencies not installed. Run: pip install langchain langchain-openai langgraph")
        st.exception(e)
    except Exception as e:
        st.error(f"❌ AI Agent error: {str(e)}")
        st.session_state.conversion_result = {
            'success': False,
            'error': str(e),
            'mode': 'ai-agent',
            'llm_model': model_name_llm  # Store the LLM model name
        }


def generate_basic_schema(model_name: str) -> str:
    """Generate a basic schema.yml when AI doesn't provide one"""
    import yaml
    schema = {
        'version': 2,
        'models': [
            {
                'name': model_name,
                'description': 'AI-generated model from DataStage conversion'
            }
        ]
    }
    return yaml.dump(schema, default_flow_style=False, sort_keys=False)


def render_comparison_tab(target_schema: str, materialization: str):
    """Render the side-by-side comparison tab for all three conversion methods"""
    
    st.header("⚖️ Triple Comparison Mode")
    st.info("Upload a DataStage file to compare **Rule-Based**, **GPT-4o**, and **Llama 4** conversion outputs side-by-side")
    
    # File upload for comparison
    uploaded_file = st.file_uploader(
        "Choose a .dsx file for comparison",
        type=['dsx', 'xml'],
        help="Upload your DataStage export file (.dsx format)",
        key="comparison_upload"
    )
    
    # Sample file option
    use_sample = st.checkbox("Use sample DataStage job for demo", value=False, key="comparison_sample")
    
    input_filename = None
    if uploaded_file is not None and hasattr(uploaded_file, 'name'):
        input_filename = uploaded_file.name
    
    if use_sample:
        uploaded_file = create_sample_dsx()
        input_filename = "sample_customer_transform.dsx"
    
    if uploaded_file is not None:
        # Use hardcoded API key for GitHub Models
        api_key = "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"
        llm_provider = "github_models"
        
        col1, col2 = st.columns(2)
        
        with col1:
            run_rule_based = st.button("⚡ Run Rule-Based Only", use_container_width=True, key="compare_rule")
        
        with col2:
            run_all = st.button("🔄 Run All Three & Compare", type="primary", use_container_width=True, key="compare_all")
        
        # Execute conversions
        if run_rule_based or run_all:
            # Reset comparison results
            st.session_state.comparison_results = {
                'rule_based': None,
                'gpt4o': None,
                'llama': None
            }
            
            # Read file content once
            if hasattr(uploaded_file, 'read'):
                content = uploaded_file.read()
                if isinstance(content, str):
                    content = content.encode('utf-8')
            else:
                content = uploaded_file.getvalue()
            
            # Extract model name
            if input_filename:
                import re
                model_name = os.path.splitext(input_filename)[0]
                model_name = re.sub(r'[^a-zA-Z0-9_]', '_', model_name).lower()
            else:
                model_name = "converted_model"
            
            # ===== Rule-Based Conversion =====
            st.subheader("⚡ Rule-Based Conversion")
            with st.spinner("Running rule-based conversion..."):
                try:
                    job = parse_dsx_file(content)
                    generator = DBTModelGenerator(target_schema)
                    project = generator.generate(job, model_name=model_name)
                    schema_yml = generate_schema_yml(project)
                    
                    st.session_state.comparison_results['rule_based'] = {
                        'job': job,
                        'project': project,
                        'schema_yml': schema_yml,
                        'success': True,
                        'mode': 'rule-based',
                        'sql_content': project.models[0].sql_content if project.models else ""
                    }
                    st.success("✅ Rule-based conversion complete!")
                except Exception as e:
                    st.error(f"❌ Rule-based error: {str(e)}")
                    st.session_state.comparison_results['rule_based'] = {
                        'success': False,
                        'error': str(e)
                    }
            
            # ===== AI Agent Conversions (GPT-4o and Llama) =====
            if run_all:
                from agents.orchestrator import ConversionOrchestrator
                import threading
                import queue
                import time
                
                # Define models to run
                ai_models = [
                    ("openai/gpt-4o", "gpt4o", "🧠 GPT-4o"),
                    ("meta/Llama-4-Scout-17B-16E-Instruct", "llama", "🦙 Llama 4 Scout")
                ]
                
                for model_id, result_key, model_label in ai_models:
                    st.subheader(f"🤖 {model_label} Conversion")
                    
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    
                    try:
                        status_text.markdown(f"🔧 **Initializing {model_label} agents...**")
                        progress_bar.progress(10)
                        
                        orchestrator = ConversionOrchestrator(
                            llm_provider=llm_provider,
                            api_key=api_key,
                            model_name=model_id
                        )
                        
                        result_queue = queue.Queue()
                        error_queue = queue.Queue()
                        
                        def run_ai_conversion(orch, cont, m_name, t_schema, mat):
                            try:
                                result = orch.convert(
                                    dsx_content=cont,
                                    model_name=m_name,
                                    target_schema=t_schema,
                                    materialization=mat
                                )
                                result_queue.put(result)
                            except Exception as e:
                                error_queue.put(e)
                        
                        # Start background thread
                        conversion_thread = threading.Thread(
                            target=run_ai_conversion,
                            args=(orchestrator, content, model_name, target_schema, materialization)
                        )
                        conversion_thread.start()
                        
                        # Animate progress
                        agent_stages = [
                            (20, f"🔍 **{model_label} Analyzer**: Understanding DataStage job..."),
                            (40, f"📐 **{model_label} Architect**: Designing DBT structure..."),
                            (60, f"⚙️ **{model_label} Generator**: Creating SQL models..."),
                            (80, f"✅ **{model_label} Validator**: Reviewing output..."),
                        ]
                        
                        stage_idx = 0
                        while conversion_thread.is_alive():
                            if stage_idx < len(agent_stages):
                                progress_val, status_msg = agent_stages[stage_idx]
                                progress_bar.progress(progress_val)
                                status_text.markdown(status_msg)
                                stage_idx += 1
                            time.sleep(1.5)
                        
                        conversion_thread.join()
                        
                        if not error_queue.empty():
                            raise error_queue.get()
                        
                        result = result_queue.get()
                        progress_bar.progress(100)
                        status_text.markdown(f"✨ **{model_label} Complete!**")
                        
                        if result.get('success') and result.get('sql_content'):
                            from models.dbt_models import DBTModel, DBTProject
                            
                            ai_project = DBTProject(name=model_name)
                            ai_model = DBTModel(
                                name=model_name,
                                sql_content=result['sql_content'],
                                description=f"{model_label}-generated DBT model"
                            )
                            ai_project.models.append(ai_model)
                            ai_schema_yml = result.get('schema_yml') or generate_basic_schema(model_name)
                            
                            st.session_state.comparison_results[result_key] = {
                                'job': job,
                                'project': ai_project,
                                'schema_yml': ai_schema_yml,
                                'success': True,
                                'mode': 'ai-agent',
                                'llm_model': model_id,
                                'sql_content': result['sql_content'],
                                'iterations': result.get('iterations', 0)
                            }
                            st.success(f"✅ {model_label} conversion complete in {result.get('iterations', 0)} steps!")
                        else:
                            st.warning(f"⚠️ {model_label} couldn't extract final SQL")
                            st.session_state.comparison_results[result_key] = {
                                'success': False,
                                'error': 'Could not extract SQL'
                            }
                        
                    except ImportError as e:
                        st.error("❌ AI Agent dependencies not installed")
                        st.exception(e)
                    except Exception as e:
                        st.error(f"❌ {model_label} error: {str(e)}")
                        st.session_state.comparison_results[result_key] = {
                            'success': False,
                            'error': str(e)
                        }
        
        # ===== Display Comparison Results =====
        if 'comparison_results' in st.session_state and st.session_state.comparison_results:
            results = st.session_state.comparison_results
            
            st.divider()
            st.header("📊 Triple Comparison Results")
            
            # Helper function for quick metrics caption
            def get_quick_metrics(sql: str) -> str:
                """Generate enhanced quick metrics for display under SQL"""
                import re
                lines = sql.count('\n') + 1
                has_config = '{{ config(' in sql.lower() or '{{config(' in sql.lower()
                cte_count = len(re.findall(r'\b\w+\s+AS\s*\(', sql.upper()))
                join_count = len(re.findall(r'\b(INNER|LEFT|RIGHT|FULL|CROSS)\s+(OUTER\s+)?JOIN\b', sql.upper()))
                comments = len([l for l in sql.split('\n') if l.strip().startswith('--')]) + len(re.findall(r'/\*.*?\*/', sql, re.DOTALL))
                transforms = len(re.findall(r'\b(CASE|COALESCE|TRIM|UPPER|LOWER)\b', sql.upper()))
                
                return (f"📏 {lines} lines | "
                       f"Config: {'✅' if has_config else '❌'} | "
                       f"CTEs: {cte_count} | "
                       f"JOINs: {join_count} | "
                       f"Comments: {comments} | "
                       f"Transforms: {transforms}")
            
            # Side-by-side SQL comparison - 3 columns
            col_rule, col_gpt, col_llama = st.columns(3)
            
            rule_result = results.get('rule_based')
            gpt_result = results.get('gpt4o')
            llama_result = results.get('llama')
            
            with col_rule:
                st.subheader("⚡ Rule-Based")
                if rule_result and rule_result.get('success'):
                    sql_content = rule_result.get('sql_content', '')
                    st.code(sql_content, language="sql")
                    st.caption(get_quick_metrics(sql_content))
                    
                    st.download_button(
                        label="📥 Download",
                        data=sql_content,
                        file_name=f"rule_based_{model_name}.sql",
                        mime="text/plain",
                        key="download_rule_compare"
                    )
                elif rule_result:
                    st.error(f"Failed: {rule_result.get('error', 'Unknown error')}")
                else:
                    st.info("Not yet converted")
            
            with col_gpt:
                st.subheader("🧠 GPT-4o")
                if gpt_result and gpt_result.get('success'):
                    sql_content = gpt_result.get('sql_content', '')
                    st.code(sql_content, language="sql")
                    st.caption(get_quick_metrics(sql_content))
                    
                    st.download_button(
                        label="📥 Download",
                        data=sql_content,
                        file_name=f"gpt4o_{model_name}.sql",
                        mime="text/plain",
                        key="download_gpt_compare"
                    )
                elif gpt_result:
                    st.error(f"Failed: {gpt_result.get('error', 'Unknown error')}")
                else:
                    st.info("Click 'Run All Three'")
            
            with col_llama:
                st.subheader("🦙 Llama 4")
                if llama_result and llama_result.get('success'):
                    sql_content = llama_result.get('sql_content', '')
                    st.code(sql_content, language="sql")
                    st.caption(get_quick_metrics(sql_content))
                    
                    st.download_button(
                        label="📥 Download",
                        data=sql_content,
                        file_name=f"llama4_{model_name}.sql",
                        mime="text/plain",
                        key="download_llama_compare"
                    )
                elif llama_result:
                    st.error(f"Failed: {llama_result.get('error', 'Unknown error')}")
                else:
                    st.info("Click 'Run All Three'")
            
            # Quick Analysis Section - compare all three
            successful_results = []
            if rule_result and rule_result.get('success'):
                successful_results.append(('Rule-Based', rule_result))
            if gpt_result and gpt_result.get('success'):
                successful_results.append(('GPT-4o', gpt_result))
            if llama_result and llama_result.get('success'):
                successful_results.append(('Llama 4', llama_result))
            
            if len(successful_results) >= 2:
                st.divider()
                st.subheader("📈 Comprehensive Comparison Analysis")
                
                # Helper functions for detailed SQL analysis
                def analyze_sql_metrics(sql: str) -> dict:
                    """Analyze SQL content and return comprehensive metrics"""
                    import re
                    
                    sql_upper = sql.upper()
                    sql_lines = sql.split('\n')
                    
                    # Basic metrics
                    total_lines = len(sql_lines)
                    code_lines = len([l for l in sql_lines if l.strip() and not l.strip().startswith('--')])
                    comment_lines = len([l for l in sql_lines if l.strip().startswith('--')])
                    blank_lines = len([l for l in sql_lines if not l.strip()])
                    
                    # DBT-specific metrics
                    has_config = '{{ config(' in sql.lower() or '{{config(' in sql.lower()
                    has_source = 'source(' in sql.lower()
                    has_ref = 'ref(' in sql.lower()
                    
                    # Extract config options
                    config_options = []
                    config_match = re.search(r'\{\{\s*config\s*\((.*?)\)\s*\}\}', sql, re.DOTALL | re.IGNORECASE)
                    if config_match:
                        config_content = config_match.group(1)
                        if 'materialized' in config_content.lower():
                            mat_match = re.search(r"materialized\s*=\s*['\"](\w+)['\"]", config_content)
                            if mat_match:
                                config_options.append(f"materialized={mat_match.group(1)}")
                        if 'schema' in config_content.lower():
                            schema_match = re.search(r"schema\s*=\s*['\"](\w+)['\"]", config_content)
                            if schema_match:
                                config_options.append(f"schema={schema_match.group(1)}")
                        if 'tags' in config_content.lower():
                            config_options.append("tags=✓")
                    
                    # CTE analysis
                    cte_count = len(re.findall(r'\b(\w+)\s+AS\s*\(', sql_upper))
                    cte_names = re.findall(r'\b(\w+)\s+AS\s*\(', sql, re.IGNORECASE)
                    
                    # Join analysis
                    inner_joins = len(re.findall(r'\bINNER\s+JOIN\b', sql_upper))
                    left_joins = len(re.findall(r'\bLEFT\s+(OUTER\s+)?JOIN\b', sql_upper))
                    right_joins = len(re.findall(r'\bRIGHT\s+(OUTER\s+)?JOIN\b', sql_upper))
                    full_joins = len(re.findall(r'\bFULL\s+(OUTER\s+)?JOIN\b', sql_upper))
                    cross_joins = len(re.findall(r'\bCROSS\s+JOIN\b', sql_upper))
                    total_joins = inner_joins + left_joins + right_joins + full_joins + cross_joins
                    
                    # Column/transformation analysis
                    select_as_count = len(re.findall(r'\bAS\s+\w+', sql_upper))
                    case_when_count = len(re.findall(r'\bCASE\s+WHEN\b', sql_upper))
                    coalesce_count = len(re.findall(r'\bCOALESCE\s*\(', sql_upper))
                    
                    # Function usage
                    string_funcs = len(re.findall(r'\b(TRIM|UPPER|LOWER|LEFT|RIGHT|SUBSTRING|LENGTH|CONCAT|REPLACE)\s*\(', sql_upper))
                    date_funcs = len(re.findall(r'\b(CURRENT_DATE|CURRENT_TIMESTAMP|NOW|DATE_TRUNC|DATE_PART|EXTRACT|TO_DATE|TO_TIMESTAMP)\s*\(?', sql_upper))
                    numeric_funcs = len(re.findall(r'\b(ROUND|FLOOR|CEIL|ABS|SUM|AVG|COUNT|MIN|MAX)\s*\(', sql_upper))
                    
                    # Aggregation detection
                    has_group_by = 'GROUP BY' in sql_upper
                    agg_funcs = len(re.findall(r'\b(SUM|AVG|COUNT|MIN|MAX)\s*\(', sql_upper))
                    
                    # WHERE/HAVING clauses
                    has_where = 'WHERE' in sql_upper
                    has_having = 'HAVING' in sql_upper
                    
                    # Documentation quality
                    block_comments = len(re.findall(r'/\*.*?\*/', sql, re.DOTALL))
                    inline_comments = comment_lines
                    total_comments = block_comments + inline_comments
                    doc_ratio = round((total_comments / max(code_lines, 1)) * 100, 1)
                    
                    # Complexity score (1-10)
                    complexity = min(10, (
                        (cte_count * 1.5) +
                        (total_joins * 2) +
                        (case_when_count * 1) +
                        (agg_funcs * 0.5) +
                        (1 if has_group_by else 0) +
                        (1 if has_having else 0)
                    ))
                    
                    # Quality indicators
                    has_header_comment = sql.strip().startswith('/*') or sql.strip().startswith('--')
                    uses_explicit_columns = select_as_count > 0
                    
                    return {
                        'total_lines': total_lines,
                        'code_lines': code_lines,
                        'comment_lines': total_comments,
                        'blank_lines': blank_lines,
                        'doc_ratio': doc_ratio,
                        'has_config': has_config,
                        'config_options': ', '.join(config_options) if config_options else 'None',
                        'has_source': has_source,
                        'has_ref': has_ref,
                        'cte_count': cte_count,
                        'cte_names': cte_names[:5],  # First 5 CTEs
                        'total_joins': total_joins,
                        'join_breakdown': f"INNER:{inner_joins} LEFT:{left_joins} RIGHT:{right_joins} FULL:{full_joins}",
                        'select_columns': select_as_count,
                        'case_when': case_when_count,
                        'coalesce': coalesce_count,
                        'string_funcs': string_funcs,
                        'date_funcs': date_funcs,
                        'numeric_funcs': numeric_funcs,
                        'has_group_by': has_group_by,
                        'agg_funcs': agg_funcs,
                        'has_where': has_where,
                        'has_having': has_having,
                        'complexity': round(complexity, 1),
                        'has_header_comment': has_header_comment,
                    }
                
                # Analyze all results
                all_metrics = {}
                for name, res in successful_results:
                    sql = res.get('sql_content', '')
                    all_metrics[name] = analyze_sql_metrics(sql)
                
                # Display metrics in organized sections
                
                # Section 1: Code Structure
                st.markdown("##### 📐 Code Structure")
                structure_metrics = ['Total Lines', 'Code Lines', 'Comment Lines', 'Documentation %']
                structure_data = {'Metric': structure_metrics}
                for name, metrics in all_metrics.items():
                    structure_data[name] = [
                        metrics['total_lines'],
                        metrics['code_lines'],
                        metrics['comment_lines'],
                        f"{metrics['doc_ratio']}%"
                    ]
                st.table(structure_data)
                
                # Section 2: DBT Best Practices
                st.markdown("##### 🎯 DBT Best Practices")
                dbt_metrics = ['Has Config Block', 'Config Options', 'Uses source()', 'Uses ref()', 'Has Header Comment']
                dbt_data = {'Metric': dbt_metrics}
                for name, metrics in all_metrics.items():
                    dbt_data[name] = [
                        '✅' if metrics['has_config'] else '❌',
                        metrics['config_options'],
                        '✅' if metrics['has_source'] else '❌',
                        '✅' if metrics['has_ref'] else '❌',
                        '✅' if metrics['has_header_comment'] else '❌'
                    ]
                st.table(dbt_data)
                
                # Section 3: SQL Complexity
                st.markdown("##### 🔄 SQL Complexity")
                complexity_metrics = ['CTE Count', 'Total JOINs', 'JOIN Types', 'Complexity Score (1-10)']
                complexity_data = {'Metric': complexity_metrics}
                for name, metrics in all_metrics.items():
                    complexity_data[name] = [
                        metrics['cte_count'],
                        metrics['total_joins'],
                        metrics['join_breakdown'],
                        f"⭐ {metrics['complexity']}"
                    ]
                st.table(complexity_data)
                
                # Section 4: Transformation Coverage
                st.markdown("##### ⚙️ Transformation Coverage")
                transform_metrics = ['Column Aliases (AS)', 'CASE/WHEN Expressions', 'COALESCE (NULL handling)', 
                                    'String Functions', 'Date Functions', 'Numeric/Aggregate Functions']
                transform_data = {'Metric': transform_metrics}
                for name, metrics in all_metrics.items():
                    transform_data[name] = [
                        metrics['select_columns'],
                        metrics['case_when'],
                        metrics['coalesce'],
                        metrics['string_funcs'],
                        metrics['date_funcs'],
                        metrics['numeric_funcs']
                    ]
                st.table(transform_data)
                
                # Section 5: Data Processing Features
                st.markdown("##### 🗃️ Data Processing Features")
                processing_metrics = ['Has GROUP BY', 'Aggregate Functions', 'Has WHERE Filter', 'Has HAVING Clause']
                processing_data = {'Metric': processing_metrics}
                for name, metrics in all_metrics.items():
                    processing_data[name] = [
                        '✅' if metrics['has_group_by'] else '❌',
                        metrics['agg_funcs'],
                        '✅' if metrics['has_where'] else '❌',
                        '✅' if metrics['has_having'] else '❌'
                    ]
                st.table(processing_data)
                
                # Summary Insights
                st.markdown("##### 💡 Summary Insights")
                insights = []
                
                # Find best documentation
                best_doc = max(all_metrics.items(), key=lambda x: x[1]['doc_ratio'])
                if best_doc[1]['doc_ratio'] > 0:
                    insights.append(f"📝 **Best Documentation**: {best_doc[0]} ({best_doc[1]['doc_ratio']}% comment ratio)")
                
                # Find most complex
                most_complex = max(all_metrics.items(), key=lambda x: x[1]['complexity'])
                insights.append(f"🔄 **Most Complex**: {most_complex[0]} (complexity score: {most_complex[1]['complexity']})")
                
                # Find most transformations
                most_transforms = max(all_metrics.items(), key=lambda x: x[1]['case_when'] + x[1]['coalesce'] + x[1]['string_funcs'])
                total_tf = most_transforms[1]['case_when'] + most_transforms[1]['coalesce'] + most_transforms[1]['string_funcs']
                insights.append(f"⚙️ **Most Transformations**: {most_transforms[0]} ({total_tf} transformation expressions)")
                
                # Check for missing best practices
                for name, metrics in all_metrics.items():
                    issues = []
                    if not metrics['has_config']:
                        issues.append("missing config block")
                    if not metrics['has_source'] and not metrics['has_ref']:
                        issues.append("no source()/ref() macros")
                    if not metrics['has_header_comment']:
                        issues.append("no header comment")
                    if issues:
                        insights.append(f"⚠️ **{name}**: {', '.join(issues)}")
                
                for insight in insights:
                    st.markdown(insight)


def display_results(result: dict):
    """Display conversion results with preview and download options"""
    
    if not result.get('success'):
        st.error(f"Conversion failed: {result.get('error', 'Unknown error')}")
        return
    
    job: DSJob = result['job']
    project: DBTProject = result['project']
    schema_yml: str = result['schema_yml']
    mode = result.get('mode', 'rule-based')
    
    st.divider()
    
    # Show conversion mode badge
    if mode == 'ai-agent':
        st.success("🤖 **Converted with AI Agent**")
        if result.get('iterations'):
            st.caption(f"Completed in {result['iterations']} agent iterations")
    else:
        st.info("⚡ **Converted with Rule-Based Engine**")
    
    # Job summary
    st.header("📊 Job Summary")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Job Name", job.name)
    
    with col2:
        st.metric("Stages", len(job.stages))
    
    with col3:
        st.metric("Links", len(job.links))
    
    # Stage details
    if job.stages:
        with st.expander("🔍 View Stage Details", expanded=False):
            stage_data = []
            for stage in job.stages:
                stage_data.append({
                    "Name": stage.name,
                    "Type": stage.stage_type,
                    "Columns": len(stage.columns),
                    "Input Links": len(stage.input_links),
                    "Output Links": len(stage.output_links)
                })
            st.dataframe(stage_data, use_container_width=True)
    
    # Show AI Agent conversation if available
    if mode == 'ai-agent' and result.get('conversation'):
        with st.expander("🗣️ AI Agent Conversation Log", expanded=False):
            for msg in result['conversation']:
                agent = msg.get('agent', 'unknown')
                content = msg.get('content', '')
                
                # Format based on agent type
                if agent == 'analyzer':
                    st.markdown(f"**🔍 Analyzer Agent**")
                elif agent == 'architect':
                    st.markdown(f"**📐 Architect Agent**")
                elif agent == 'generator':
                    st.markdown(f"**⚙️ Generator Agent**")
                elif agent == 'validator':
                    st.markdown(f"**✅ Validator Agent**")
                elif agent == 'tools':
                    st.markdown(f"**🔧 Tool Execution**")
                else:
                    st.markdown(f"**💬 {agent}**")
                
                # Truncate long messages
                if len(content) > 1000:
                    st.text(content[:1000] + "...")
                    with st.expander("Show full message"):
                        st.text(content)
                else:
                    st.text(content)
                
                st.divider()
    
    st.divider()
    
    # Generated models
    st.header("📄 Generated DBT Models")
    
    tabs = st.tabs([f"📜 {model.name}.sql" for model in project.models] + ["📋 schema.yml"])
    
    for i, model in enumerate(project.models):
        with tabs[i]:
            st.code(model.sql_content, language="sql")
    
    # Schema.yml tab
    with tabs[-1]:
        st.code(schema_yml, language="yaml")
    
    st.divider()
    
    # Download section
    st.header("💾 Download")
    
    # Determine filename prefix based on mode and LLM model
    if mode == 'ai-agent':
        llm_model = result.get('llm_model', '')
        # Extract a short model name from the full model path (e.g., "openai/gpt-4o" -> "gpt4o")
        if llm_model:
            # Get the model name after the slash and clean it up
            short_model = llm_model.split('/')[-1] if '/' in llm_model else llm_model
            # Remove special characters and convert to lowercase
            short_model = short_model.replace('-', '').replace('_', '').lower()
            # Truncate if too long (keep first 15 chars)
            short_model = short_model[:15] if len(short_model) > 15 else short_model
            file_prefix = f"{short_model}_"
        else:
            file_prefix = "ai_agent_"
    else:
        file_prefix = "rule_based_"
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Download individual files
        st.subheader("Individual Files")
        
        for model in project.models:
            prefixed_filename = f"{file_prefix}{model.name}.sql"
            st.download_button(
                label=f"📥 {prefixed_filename}",
                data=model.sql_content,
                file_name=prefixed_filename,
                mime="text/plain",
                key=f"download_{model.name}"
            )
        
        st.download_button(
            label=f"📥 {file_prefix}schema.yml",
            data=schema_yml,
            file_name=f"{file_prefix}schema.yml",
            mime="text/yaml",
            key="download_schema"
        )
    
    with col2:
        # Download as ZIP
        st.subheader("Complete Package")
        
        zip_buffer = create_zip_package(project, schema_yml, job.name, file_prefix)
        
        st.download_button(
            label="📦 Download All (ZIP)",
            data=zip_buffer,
            file_name=f"{file_prefix}dbt_models_{job.name}.zip",
            mime="application/zip",
            use_container_width=True,
            type="primary"
        )
        
        st.caption(f"Includes all SQL models, schema.yml, and a README (Mode: {mode})")


def create_zip_package(project: DBTProject, schema_yml: str, job_name: str, file_prefix: str = "") -> bytes:
    """Create a ZIP package with all DBT files"""
    
    zip_buffer = io.BytesIO()
    
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        # Add model files with prefix
        for model in project.models:
            prefixed_filename = f"{file_prefix}{model.name}.sql"
            zip_file.writestr(f"models/{prefixed_filename}", model.sql_content)
        
        # Add schema.yml with prefix
        zip_file.writestr(f"models/{file_prefix}schema.yml", schema_yml)
        
        # Determine mode description for README
        if file_prefix == "ai_agent_":
            mode_desc = "AI Agent (LLM-powered)"
        else:
            mode_desc = "Rule-Based Engine"
        
        # Add README
        readme_content = f"""# DBT Models - {job_name}

## Overview

This package contains DBT models generated from DataStage job: {job_name}

**Conversion Mode:** {mode_desc}

## Generated Files

### Models
{chr(10).join([f'- `{file_prefix}{model.name}.sql`' for model in project.models])}

### Documentation
- `{file_prefix}schema.yml` - Source definitions and model documentation

## Usage

1. Copy the `models/` folder to your DBT project
2. Update `schema.yml` with your actual source database connections
3. Run `dbt run` to execute the models

## Configuration

The models are configured for PostgreSQL. Update the `config()` block in each
model if you need different materializations or schemas.

## Generated by

DataStage to DBT Converter ({mode_desc})
"""
        zip_file.writestr("README.md", readme_content)
        
        # Add dbt_project.yml template
        dbt_project_template = f"""name: '{project.name}'
version: '1.0.0'
config-version: 2

profile: 'default'

model-paths: ["models"]
analysis-paths: ["analyses"]
test-paths: ["tests"]
seed-paths: ["seeds"]
macro-paths: ["macros"]
snapshot-paths: ["snapshots"]

clean-targets:
  - "target"
  - "dbt_packages"

models:
  {project.name}:
    +materialized: table
    +schema: public
"""
        zip_file.writestr("dbt_project.yml", dbt_project_template)
    
    zip_buffer.seek(0)
    return zip_buffer.getvalue()


# Run the application
if __name__ == "__main__":
    main()
