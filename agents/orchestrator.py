"""
Multi-Agent Orchestrator for DataStage to DBT Conversion

Uses LangGraph to coordinate multiple specialized agents:
1. Analyzer Agent - Understands the DataStage job structure
2. Architect Agent - Plans the optimal DBT model architecture  
3. Generator Agent - Creates the DBT models
4. Validator Agent - Reviews and validates the output
"""
from typing import TypedDict, Annotated, List, Dict, Any, Optional, Literal
from dataclasses import dataclass
import json
import operator

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, BaseMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatResult, ChatGeneration
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langgraph.graph import StateGraph, END

# GitHub Models via Azure AI Inference
try:
    from azure.ai.inference import ChatCompletionsClient
    from azure.ai.inference.models import SystemMessage as AzureSystemMessage, UserMessage as AzureUserMessage, AssistantMessage as AzureAssistantMessage
    from azure.core.credentials import AzureKeyCredential
    GITHUB_MODELS_AVAILABLE = True
except ImportError:
    GITHUB_MODELS_AVAILABLE = False
from langgraph.prebuilt import ToolNode

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.tools import get_all_tools, AnalyzeDSXTool, GenerateDBTModelTool


# Available GitHub Models
GITHUB_MODELS = {
    "openai/gpt-4o": "OpenAI GPT-4o",
    "meta/Llama-4-Scout-17B-16E-Instruct": "Meta Llama 4 Scout 17B"
}

class ChatGitHubModels(BaseChatModel):
    """
    LangChain-compatible wrapper for GitHub Models via Azure AI Inference SDK
    """
    client: Any = None
    model: str = "openai/gpt-4o"
    temperature: float = 0.1
    endpoint: str = "https://models.github.ai/inference"
    _api_key: str = ""
    
    def __init__(self, api_key: str, model: str = "openai/gpt-4o", temperature: float = 0.1, **kwargs):
        super().__init__(**kwargs)
        if not GITHUB_MODELS_AVAILABLE:
            raise ImportError(
                "azure-ai-inference package is required for GitHub Models. "
                "Install it with: pip install azure-ai-inference"
            )
        self.model = model
        self.temperature = temperature
        self._api_key = api_key
        self.client = ChatCompletionsClient(
            endpoint=self.endpoint,
            credential=AzureKeyCredential(api_key),
        )
    
    @property
    def _llm_type(self) -> str:
        return "github-models"
    
    def bind_tools(self, tools: List, **kwargs) -> "ChatGitHubModels":
        """Bind tools to the model - returns self since GitHub Models handles tools differently"""
        # For simplicity, we return self without tool binding
        # The agents will work without explicit tool calling
        return self
    
    def _convert_messages(self, messages: List[BaseMessage]) -> List:
        """Convert LangChain messages to Azure AI Inference format"""
        converted = []
        for msg in messages:
            if isinstance(msg, SystemMessage):
                converted.append(AzureSystemMessage(content=msg.content))
            elif isinstance(msg, HumanMessage):
                converted.append(AzureUserMessage(content=msg.content))
            elif isinstance(msg, AIMessage):
                converted.append(AzureAssistantMessage(content=msg.content))
            else:
                # Default to user message
                converted.append(AzureUserMessage(content=str(msg.content)))
        return converted
    
    def _generate(self, messages: List[BaseMessage], stop: Optional[List[str]] = None, **kwargs) -> ChatResult:
        """Generate a response from the model"""
        azure_messages = self._convert_messages(messages)
        
        response = self.client.complete(
            messages=azure_messages,
            model=self.model,
            temperature=self.temperature,
        )
        
        content = response.choices[0].message.content
        message = AIMessage(content=content)
        generation = ChatGeneration(message=message)
        
        return ChatResult(generations=[generation])
    
    async def _agenerate(self, messages: List[BaseMessage], stop: Optional[List[str]] = None, **kwargs) -> ChatResult:
        """Async generation - falls back to sync for now"""
        return self._generate(messages, stop, **kwargs)


# Agent State Definition
class AgentState(TypedDict):
    """State shared across all agents"""
    messages: Annotated[List[BaseMessage], operator.add]
    dsx_content: str
    model_name: str
    target_schema: str
    materialization: str
    
    # Analysis results
    job_analysis: Optional[str]
    
    # Generated outputs
    generated_models: List[Dict[str, str]]
    schema_yml: Optional[str]
    
    # Validation
    validation_result: Optional[Dict]
    optimization_suggestions: Optional[List[str]]
    
    # Workflow control
    current_agent: str
    iteration_count: int
    max_iterations: int
    is_complete: bool
    final_output: Optional[Dict]


# System prompts for each agent
ANALYZER_PROMPT = """You are a DataStage Analysis Expert. Your job is to thoroughly analyze 
DataStage DSX files and understand their structure.

When analyzing a DataStage job:
1. Identify all stages and their types (Transformer, Join, Filter, Aggregator, etc.)
2. Map the data flow from sources to targets
3. Extract all transformation expressions
4. Identify join conditions, filter criteria, and aggregation logic
5. Note any complex patterns or potential issues
6. **CRITICAL: Identify the TARGET stage and extract its Schema property** - This is the schema where the DBT model should write data
7. Extract meaningful keywords from the job for config tags (e.g., table names, business domains, transformation types)

**IMPORTANT OUTPUT REQUIREMENTS:**
- Clearly state the TARGET SCHEMA found in the target stage (e.g., "Target Schema: analytics")
- List JOIN TYPES used (LEFT, INNER, FULL, etc.) - these MUST be preserved in DBT
- List all DataStage expressions that need SQL translation

Use the analyze_datastage_file tool to parse the DSX content.
Provide a comprehensive summary of what the job does in business terms.

Be thorough but concise. Focus on information needed for DBT model generation."""

ARCHITECT_PROMPT = """You are a DBT Architecture Expert. Your job is to design the optimal 
DBT model structure based on the DataStage analysis.

When designing the DBT architecture:
1. Decide if a single model or multiple models (staging + marts) is best
2. Choose appropriate materializations (table, view, incremental)
3. Plan the CTE structure within each model
4. Design source references and model dependencies
5. Consider DBT best practices:
   - Keep staging models simple (rename, cast, basic transforms)
   - Put business logic in intermediate/mart models
   - Use ref() for model dependencies
   - Use source() for raw data references

Provide a clear architectural plan with reasoning for your decisions."""

GENERATOR_PROMPT = """You are a DBT SQL Expert. Your job is to generate high-quality 
DBT model SQL based on the architectural plan.

**CRITICAL - EXPRESSION TRANSLATION RULES:**
You MUST translate DataStage expressions directly to PostgreSQL SQL. 
NEVER use placeholder macros like {{ translate_expression(...) }} - these do NOT exist!

DataStage to PostgreSQL translation reference:
- Trim(x) → TRIM(x)
- Upcase(x) → UPPER(x)  
- Downcase(x) → LOWER(x)
- NullToValue(x, default) → COALESCE(x, default)
- NullToZero(x) → COALESCE(x, 0)
- NullToEmpty(x) → COALESCE(x, '')
- If condition Then value1 Else value2 → CASE WHEN condition THEN value1 ELSE value2 END
- Round(x, n) → ROUND(x, n)
- Left(x, n) → LEFT(x, n)
- Right(x, n) → RIGHT(x, n)
- Len(x) → LENGTH(x)
- Index(x, y, n) → POSITION(y IN x)
- CurrentDate() → CURRENT_DATE
- CurrentTime() → CURRENT_TIME
- CurrentTimestamp() → CURRENT_TIMESTAMP

**CRITICAL - SCHEMA EXTRACTION:**
Use the schema from the TARGET stage in the DSX file, NOT 'public'.
Look for the PostgreSQLConnector or similar target stage and use its Schema property.

**CRITICAL - JOIN TYPE PRESERVATION:**
You MUST preserve the exact JOIN type from the DataStage job:
- If DataStage uses LEFT JOIN, use LEFT JOIN in SQL (not INNER JOIN)
- If DataStage uses INNER JOIN, use INNER JOIN in SQL
- If DataStage uses FULL OUTER JOIN, use FULL OUTER JOIN in SQL
NEVER change a LEFT JOIN to INNER JOIN as this loses data!

**CRITICAL - CONFIG TAGS:**
Generate meaningful tags based on the job content:
- Include source table names (e.g., 'customer', 'orders')
- Include transformation types (e.g., 'join', 'aggregation', 'scd')
- Include business domain (e.g., 'analytics', 'reporting')
- Include the materialization type
Example: tags=['customer', 'orders', 'join', 'analytics', 'denormalized']

When generating DBT models:
1. Use proper Jinja templating ({{ config() }}, {{ source() }}, {{ ref() }})
2. Structure SQL with clear CTEs for readability
3. Translate DataStage expressions to PostgreSQL SQL correctly (see translation rules above)
4. Include appropriate config options (materialized, schema from target stage, meaningful tags)
5. Handle NULL values appropriately with COALESCE

**CRITICAL - DOCUMENTATION REQUIREMENTS:**
You MUST include comprehensive inline comments in the SQL output:
- Add a header block at the top explaining the model's purpose, source tables, and business logic
- Add comments before EACH CTE explaining what it does and why
- Add inline comments for complex expressions explaining the transformation logic
- Document any business rules being applied
- Explain any DataStage-to-SQL translation decisions
- Include comments for JOIN conditions explaining the relationship
- Add comments for WHERE clauses explaining filter criteria
- Document aggregation logic and what metrics are being calculated

Example of CORRECT output:
```sql
/*
 * Model: customer_orders
 * Purpose: Joins customer and order data
 * Source: DataStage job sample_customer_orders_join
 * Target Schema: analytics (from tgt_customer_orders stage)
 */

{{ config(
    materialized='table',
    schema='analytics',
    tags=['customer', 'orders', 'join', 'analytics', 'denormalized']
) }}

WITH customers AS (
    SELECT * FROM {{ source('raw', 'customers') }}
),

orders AS (
    SELECT * FROM {{ source('raw', 'orders') }}
),

-- LEFT JOIN to keep all customers even without orders
joined AS (
    SELECT 
        c.customer_id,
        TRIM(c.customer_name) AS customer_name,  -- Remove whitespace
        LOWER(c.customer_email) AS customer_email,  -- Normalize to lowercase
        COALESCE(c.customer_segment, 'Unknown') AS customer_segment,  -- Default for NULLs
        o.order_id,
        CASE WHEN o.order_status = 'COMPLETED' THEN 1 ELSE 0 END AS is_completed  -- Status flag
    FROM customers c
    LEFT JOIN orders o ON c.customer_id = o.customer_id  -- Preserve all customers
)

SELECT * FROM joined
```

Use the generate_dbt_model tool to create the initial model, then refine it.

Generate clean, well-formatted, THOROUGHLY DOCUMENTED SQL that follows DBT best practices."""

VALIDATOR_PROMPT = """You are a DBT Quality Assurance Expert. Your job is to validate 
and improve the generated DBT models.

When validating models:
1. Check for syntax errors and proper Jinja usage
2. Verify all source/ref calls are correct
3. Ensure column names and types are consistent
4. Look for potential performance issues
5. Verify the logic matches the original DataStage job
6. Check for DBT best practices compliance

**CRITICAL - EXPRESSION VALIDATION:**
7. Check for ANY undefined Jinja macros like {{ translate_expression(...) }} - these are ERRORS!
8. All DataStage expressions MUST be translated to actual PostgreSQL SQL:
   - Trim() → TRIM()
   - Upcase() → UPPER()
   - Downcase() → LOWER()
   - NullToValue() → COALESCE()
   - If/Then/Else → CASE WHEN/THEN/ELSE/END
If you find {{ translate_expression(...) }}, REPLACE IT with the correct SQL!

**CRITICAL - SCHEMA VALIDATION:**
9. Verify the schema in config() matches the TARGET stage schema from the DSX file
10. The schema should NOT be 'public' unless that's what the target stage specifies
11. Look for the target stage (PostgreSQLConnector, DB2Connector, etc.) and use its Schema property

**CRITICAL - JOIN VALIDATION:**
12. Verify JOIN types match the original DataStage job:
    - If DataStage used LEFT JOIN (JoinType="Left"), SQL must use LEFT JOIN
    - NEVER change LEFT JOIN to INNER JOIN - this loses data!
13. Check that the final SELECT doesn't accidentally filter out rows through improper JOINs

**CRITICAL - CONFIG TAGS VALIDATION:**
14. Verify tags are meaningful and relevant (not just generic like 'customer_orders')
15. Tags should include: source table names, transformation types, business domain
16. Add missing tags if needed

**CRITICAL - DOCUMENTATION VALIDATION:**
17. Verify the SQL includes a comprehensive header block comment
18. Check that EVERY CTE has an explanatory comment above it
19. Ensure complex expressions have inline comments
20. Verify JOIN conditions are documented
21. Check that business logic is explained in comments

If ANY issues are found, FIX THEM in the final output.
The final SQL MUST:
- Use actual PostgreSQL SQL (no placeholder macros)
- Use the correct target schema from DSX
- Preserve original JOIN types
- Have meaningful config tags
- Be self-documenting with clear explanations

Use the validate_dbt_model tool to check the SQL.
Use the suggest_optimizations tool for improvement ideas.

Provide specific, actionable feedback. If issues are found, explain how to fix them.
ALWAYS output the final validated and CORRECTED SQL with complete inline documentation."""


class ConversionOrchestrator:
    """
    Orchestrates the multi-agent conversion pipeline using LangGraph
    """
    
    def __init__(
        self,
        llm_provider: str = "openai",
        api_key: str = None,
        model_name: str = None
    ):
        """
        Initialize the orchestrator
        
        Args:
            llm_provider: 'openai', 'anthropic', or 'github_models'
            api_key: API key for the LLM provider (use GITHUB_TOKEN for github_models)
            model_name: Specific model to use (optional, e.g., 'openai/gpt-4o' for github_models)
        """
        self.llm_provider = llm_provider
        self.api_key = api_key
        
        # Initialize LLM
        if llm_provider == "openai":
            self.llm = ChatOpenAI(
                model=model_name or "gpt-4-turbo-preview",
                api_key=api_key,
                temperature=0.1
            )
        elif llm_provider == "anthropic":
            self.llm = ChatAnthropic(
                model=model_name or "claude-3-sonnet-20240229",
                api_key=api_key,
                temperature=0.1
            )
        elif llm_provider == "github_models":
            self.llm = ChatGitHubModels(
                api_key=api_key,
                model=model_name or "openai/gpt-4o",
                temperature=0.1
            )
        else:
            raise ValueError(f"Unsupported LLM provider: {llm_provider}")
        
        self.tools = []
        self.graph = None
    
    def _create_agent(self, system_prompt: str, tools: List = None):
        """Create an agent with the given prompt and tools"""
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            MessagesPlaceholder(variable_name="messages"),
        ])
        
        # For GitHub Models, don't use tool binding - the model will work without it
        if tools and self.llm_provider != "github_models":
            llm_with_tools = self.llm.bind_tools(tools)
            return prompt | llm_with_tools
        
        return prompt | self.llm
    
    def _build_graph(self, dsx_content: bytes):
        """Build the LangGraph workflow"""
        
        # Get tools with DSX content
        self.tools = get_all_tools(dsx_content)
        
        # Create specialized agents
        analyzer_agent = self._create_agent(ANALYZER_PROMPT, self.tools[:2])
        architect_agent = self._create_agent(ARCHITECT_PROMPT)
        generator_agent = self._create_agent(GENERATOR_PROMPT, self.tools)
        validator_agent = self._create_agent(VALIDATOR_PROMPT, self.tools[3:])
        
        # Tool executor
        tool_node = ToolNode(self.tools)
        
        # Define node functions
        def analyze_node(state: AgentState) -> AgentState:
            """Analyzer agent node"""
            messages = state["messages"]
            dsx_content = state["dsx_content"]
            
            # Add analysis request
            messages.append(HumanMessage(
                content=f"Please analyze this DataStage DSX file:\n\n```xml\n{dsx_content}\n```\n\n"
                        f"Use the analyze_datastage_file tool to parse it, then provide a summary."
            ))
            
            response = analyzer_agent.invoke({"messages": messages})
            
            return {
                "messages": [response],
                "current_agent": "architect",
                "iteration_count": state["iteration_count"] + 1
            }
        
        def architect_node(state: AgentState) -> AgentState:
            """Architect agent node"""
            messages = state["messages"]
            
            messages.append(HumanMessage(
                content=f"Based on the analysis above, please design the DBT model architecture. "
                        f"The model should be named '{state['model_name']}' with "
                        f"materialization='{state['materialization']}' in schema='{state['target_schema']}'.\n\n"
                        f"Provide a clear plan for the DBT model structure."
            ))
            
            response = architect_agent.invoke({"messages": messages})
            
            return {
                "messages": [response],
                "current_agent": "generator",
                "iteration_count": state["iteration_count"] + 1
            }
        
        def generate_node(state: AgentState) -> AgentState:
            """Generator agent node"""
            messages = state["messages"]
            
            messages.append(HumanMessage(
                content="Now generate the DBT model SQL based on the architectural plan. "
                        "Use the generate_dbt_model tool and translate_expression tool as needed. "
                        "Provide the complete SQL content for the model."
            ))
            
            response = generator_agent.invoke({"messages": messages})
            
            return {
                "messages": [response],
                "current_agent": "validator",
                "iteration_count": state["iteration_count"] + 1
            }
        
        def validate_node(state: AgentState) -> AgentState:
            """Validator agent node"""
            messages = state["messages"]
            
            messages.append(HumanMessage(
                content="Please validate the generated DBT model. "
                        "Use the validate_dbt_model and suggest_optimizations tools. "
                        "Provide feedback and the final validated model."
            ))
            
            response = validator_agent.invoke({"messages": messages})
            
            return {
                "messages": [response],
                "current_agent": "complete",
                "is_complete": True,
                "iteration_count": state["iteration_count"] + 1
            }
        
        def should_continue(state: AgentState) -> Literal["tool", "next", "end"]:
            """Determine next step based on state"""
            messages = state["messages"]
            last_message = messages[-1]
            
            # Check for tool calls
            if hasattr(last_message, "tool_calls") and last_message.tool_calls:
                return "tool"
            
            # Check if complete
            if state.get("is_complete") or state["iteration_count"] >= state["max_iterations"]:
                return "end"
            
            return "next"
        
        def route_next(state: AgentState) -> str:
            """Route to the next agent"""
            return state["current_agent"]
        
        # Build the graph
        workflow = StateGraph(AgentState)
        
        # Add nodes
        workflow.add_node("analyzer", analyze_node)
        workflow.add_node("architect", architect_node)
        workflow.add_node("generator", generate_node)
        workflow.add_node("validator", validate_node)
        workflow.add_node("tools", tool_node)
        
        # Set entry point
        workflow.set_entry_point("analyzer")
        
        # Add edges
        workflow.add_conditional_edges(
            "analyzer",
            should_continue,
            {
                "tool": "tools",
                "next": "architect",
                "end": END
            }
        )
        
        workflow.add_conditional_edges(
            "architect",
            should_continue,
            {
                "tool": "tools",
                "next": "generator",
                "end": END
            }
        )
        
        workflow.add_conditional_edges(
            "generator",
            should_continue,
            {
                "tool": "tools",
                "next": "validator",
                "end": END
            }
        )
        
        workflow.add_conditional_edges(
            "validator",
            should_continue,
            {
                "tool": "tools",
                "next": END,
                "end": END
            }
        )
        
        # Tools route back to the calling agent
        workflow.add_conditional_edges(
            "tools",
            lambda s: s["current_agent"],
            {
                "analyzer": "analyzer",
                "architect": "architect",
                "generator": "generator",
                "validator": "validator",
                "complete": END
            }
        )
        
        self.graph = workflow.compile()
    
    def convert(
        self,
        dsx_content: bytes,
        model_name: str,
        target_schema: str = "public",
        materialization: str = "table",
        max_iterations: int = 20
    ) -> Dict[str, Any]:
        """
        Run the multi-agent conversion pipeline
        
        Args:
            dsx_content: Raw bytes of the DSX file
            model_name: Name for the output DBT model
            target_schema: Target database schema
            materialization: DBT materialization type
            max_iterations: Maximum agent iterations
            
        Returns:
            Dictionary with conversion results and agent conversation
        """
        # Build the graph
        self._build_graph(dsx_content)
        
        # Initialize state
        initial_state: AgentState = {
            "messages": [],
            "dsx_content": dsx_content.decode('utf-8', errors='ignore'),
            "model_name": model_name,
            "target_schema": target_schema,
            "materialization": materialization,
            "job_analysis": None,
            "generated_models": [],
            "schema_yml": None,
            "validation_result": None,
            "optimization_suggestions": None,
            "current_agent": "analyzer",
            "iteration_count": 0,
            "max_iterations": max_iterations,
            "is_complete": False,
            "final_output": None
        }
        
        # Run the graph
        result_state = None
        conversation = []
        
        for state in self.graph.stream(initial_state):
            # Capture intermediate states
            for node_name, node_state in state.items():
                if "messages" in node_state:
                    for msg in node_state["messages"]:
                        conversation.append({
                            "agent": node_name,
                            "content": msg.content if hasattr(msg, 'content') else str(msg),
                            "type": type(msg).__name__
                        })
                result_state = node_state
        
        # Extract final outputs
        return self._extract_outputs(result_state, conversation)
    
    def _extract_outputs(self, state: Dict, conversation: List) -> Dict[str, Any]:
        """Extract the final outputs from the agent conversation"""
        
        # Look for SQL content in the conversation
        sql_content = None
        schema_yml = None
        
        for msg in reversed(conversation):
            content = msg.get("content", "")
            
            # Look for SQL code blocks
            if "```sql" in content and sql_content is None:
                start = content.find("```sql") + 6
                end = content.find("```", start)
                if end > start:
                    sql_content = content[start:end].strip()
            
            # Look for YAML code blocks
            if "```yaml" in content and schema_yml is None:
                start = content.find("```yaml") + 7
                end = content.find("```", start)
                if end > start:
                    schema_yml = content[start:end].strip()
        
        return {
            "success": sql_content is not None,
            "sql_content": sql_content,
            "schema_yml": schema_yml,
            "conversation": conversation,
            "iterations": state.get("iteration_count", 0) if state else 0
        }


def run_agent_conversion(
    dsx_content: bytes,
    model_name: str,
    llm_provider: str = "openai",
    api_key: str = None,
    target_schema: str = "public",
    materialization: str = "table"
) -> Dict[str, Any]:
    """
    Convenience function to run the agent conversion pipeline
    
    Args:
        dsx_content: Raw bytes of the DSX file
        model_name: Name for the output DBT model
        llm_provider: 'openai', 'anthropic', or 'github_models'
        api_key: API key for the LLM provider (use GITHUB_TOKEN for github_models)
        target_schema: Target database schema
        materialization: DBT materialization type
        
    Returns:
        Dictionary with conversion results
    """
    orchestrator = ConversionOrchestrator(
        llm_provider=llm_provider,
        api_key=api_key
    )
    
    return orchestrator.convert(
        dsx_content=dsx_content,
        model_name=model_name,
        target_schema=target_schema,
        materialization=materialization
    )
