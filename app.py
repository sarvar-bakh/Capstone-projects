# Save this as app.py in C:\Users\Sarvar\Documents\Capstone 1 L1\
import streamlit as st
import openai
import sqlite3
import pandas as pd
import plotly.express as px
import json
import os
from datetime import datetime, timedelta
import random

print("=" * 50)
print("STARTING APPLICATION FROM:", os.getcwd())
print("=" * 50)

# ============================================
# CONFIGURATION
# ============================================
OPENAI_API_KEY = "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"

# Initialize OpenAI client
try:
    client = openai.OpenAI(api_key=OPENAI_API_KEY)
    print("✅ OpenAI client initialized successfully")
except Exception as e:
    print(f"❌ OpenAI initialization error: {e}")
    client = None


# ============================================
# DATABASE SETUP - SIMPLE VERSION
# ============================================
def init_database():
    """Initialize database with sample data"""
    print("📦 Initializing database...")

    # Use absolute path to avoid confusion
    db_path = "capstone_database.db"

    conn = sqlite3.connect(db_path, check_same_thread=False)
    cursor = conn.cursor()

    # Create sales table
    cursor.execute('''
                   CREATE TABLE IF NOT EXISTS sales
                   (
                       id
                       INTEGER
                       PRIMARY
                       KEY
                       AUTOINCREMENT,
                       date
                       TEXT,
                       product
                       TEXT,
                       category
                       TEXT,
                       region
                       TEXT,
                       quantity
                       INTEGER,
                       revenue
                       REAL,
                       customer_id
                       TEXT
                   )
                   ''')

    # Create support tickets table
    cursor.execute('''
                   CREATE TABLE IF NOT EXISTS support_tickets
                   (
                       id
                       INTEGER
                       PRIMARY
                       KEY
                       AUTOINCREMENT,
                       ticket_id
                       TEXT
                       UNIQUE,
                       title
                       TEXT,
                       description
                       TEXT,
                       status
                       TEXT
                       DEFAULT
                       'Open',
                       priority
                       TEXT,
                       created_date
                       TEXT
                   )
                   ''')

    # Check if we need to generate data
    cursor.execute("SELECT COUNT(*) FROM sales")
    count = cursor.fetchone()[0]

    if count < 500:
        print(f"Generating sample data (currently {count} records)...")
        generate_sample_data(cursor, 600)

    conn.commit()
    print(f"✅ Database ready with {count if count >= 500 else 600} records")
    return conn


def generate_sample_data(cursor, num_records):
    """Generate sample sales data"""
    products = ["Laptop", "Smartphone", "Tablet", "Monitor", "Keyboard",
                "Mouse", "Headphones", "Printer", "Router", "Camera"]
    categories = ["Electronics", "Computers", "Accessories"]
    regions = ["North", "South", "East", "West", "Central"]

    for i in range(num_records):
        date = (datetime.now() - timedelta(days=random.randint(0, 365))).strftime('%Y-%m-%d')
        product = random.choice(products)
        category = random.choice(categories)
        region = random.choice(regions)
        quantity = random.randint(1, 10)
        revenue = round(random.uniform(100, 5000), 2)
        customer_id = f"CUST{random.randint(1000, 9999)}"

        cursor.execute('''
                       INSERT INTO sales (date, product, category, region, quantity, revenue, customer_id)
                       VALUES (?, ?, ?, ?, ?, ?, ?)
                       ''', (date, product, category, region, quantity, revenue, customer_id))

    print(f"✅ Generated {num_records} sales records")


# Initialize database
conn = init_database()


# ============================================
# DATABASE FUNCTIONS
# ============================================
def get_database_stats():
    """Get database statistics"""
    cursor = conn.cursor()
    stats = {}

    cursor.execute("SELECT COUNT(*) FROM sales")
    stats['total_sales'] = cursor.fetchone()[0]

    cursor.execute("SELECT SUM(revenue), AVG(revenue) FROM sales")
    total_rev, avg_rev = cursor.fetchone()
    stats['total_revenue'] = round(total_rev or 0, 2)
    stats['avg_sale'] = round(avg_rev or 0, 2)

    cursor.execute("SELECT COUNT(DISTINCT customer_id) FROM sales")
    stats['unique_customers'] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM support_tickets WHERE status = 'Open'")
    stats['open_tickets'] = cursor.fetchone()[0]

    cursor.execute("""
                   SELECT product, SUM(quantity) as total_qty
                   FROM sales
                   GROUP BY product
                   ORDER BY total_qty DESC LIMIT 5
                   """)
    stats['top_products'] = cursor.fetchall()

    return stats


def execute_safe_query(query):
    """Execute a safe SQL query"""
    print(f"🔍 Executing query: {query[:50]}...")

    # Safety check
    query_lower = query.strip().lower()
    dangerous = ['drop', 'delete', 'truncate', 'alter', 'update', 'insert']

    if any(keyword in query_lower for keyword in dangerous):
        return {"success": False, "error": "Dangerous operation blocked"}

    if not query_lower.startswith('select'):
        return {"success": False, "error": "Only SELECT queries allowed"}

    try:
        df = pd.read_sql_query(query, conn)
        return {
            "success": True,
            "data": df.to_dict('records'),
            "columns": df.columns.tolist(),
            "row_count": len(df)
        }
    except Exception as e:
        print(f"❌ Query error: {e}")
        return {"success": False, "error": str(e)}


def create_support_ticket(title, description, priority="Medium"):
    """Create a support ticket"""
    cursor = conn.cursor()
    ticket_id = f"TICKET-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    created_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    try:
        cursor.execute('''
                       INSERT INTO support_tickets (ticket_id, title, description, priority, created_date)
                       VALUES (?, ?, ?, ?, ?)
                       ''', (ticket_id, title, description, priority, created_date))

        conn.commit()
        print(f"✅ Created ticket: {ticket_id}")

        return {
            "success": True,
            "ticket_id": ticket_id,
            "message": f"Support ticket '{ticket_id}' created with {priority} priority."
        }
    except Exception as e:
        print(f"❌ Ticket creation error: {e}")
        return {"success": False, "error": str(e)}


# ============================================
# AI AGENT WITH FUNCTION CALLING
# ============================================
def get_agent_tools():
    """Define tools for OpenAI function calling"""
    return [
        {
            "type": "function",
            "function": {
                "name": "query_database",
                "description": "Execute SELECT queries to get data from database",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "SQL SELECT query"}
                    },
                    "required": ["query"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_database_stats",
                "description": "Get database statistics",
                "parameters": {
                    "type": "object",
                    "properties": {}
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "create_support_ticket",
                "description": "Create a support ticket",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "description": {"type": "string"},
                        "priority": {
                            "type": "string",
                            "enum": ["Low", "Medium", "High", "Critical"]
                        }
                    },
                    "required": ["title", "description"]
                }
            }
        }
    ]


def get_ai_response(user_query):
    """Get response from OpenAI"""
    if client is None:
        return "⚠️ OpenAI client not initialized. Please check your API key."

    try:
        messages = [
            {
                "role": "system",
                "content": """You are a Data Insights Assistant. Help users analyze sales data.
                Use function calls to query the database.
                Only use SELECT queries.
                Be helpful and concise."""
            },
            {"role": "user", "content": user_query}
        ]

        # First API call
        response = client.chat.completions.create(
            model="gpt-4",
            messages=messages,
            tools=get_agent_tools(),
            tool_choice="auto",
            temperature=0.1
        )

        response_message = response.choices[0].message

        if response_message.tool_calls:
            # Process tool calls
            for tool_call in response_message.tool_calls:
                tool_name = tool_call.function.name
                arguments = json.loads(tool_call.function.arguments)

                print(f"🛠️ Executing tool: {tool_name}")

                # Execute tool
                if tool_name == "query_database":
                    result = execute_safe_query(arguments.get("query", ""))
                elif tool_name == "get_database_stats":
                    result = {"success": True, "stats": get_database_stats()}
                elif tool_name == "create_support_ticket":
                    title = arguments.get("title", "")
                    description = arguments.get("description", "")
                    priority = arguments.get("priority", "Medium")
                    result = create_support_ticket(title, description, priority)
                else:
                    result = {"success": False, "error": "Unknown tool"}

                # Add tool result to messages
                messages.append({
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [tool_call]
                })

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result),
                    "name": tool_name
                })

            # Get final response
            final_response = client.chat.completions.create(
                model="gpt-4",
                messages=messages,
                temperature=0.1
            )

            return final_response.choices[0].message.content
        else:
            return response_message.content

    except Exception as e:
        print(f"❌ OpenAI API error: {e}")
        return f"I encountered an error: {str(e)}. Please try a simpler query or create a support ticket."


# ============================================
# STREAMLIT UI
# ============================================
st.set_page_config(
    page_title="Data Insights Agent",
    page_icon="📊",
    layout="wide"
)

st.title("🤖 Data Insights Agent")
st.write("Chat with your data using natural language")

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "show_ticket_form" not in st.session_state:
    st.session_state.show_ticket_form = False

# Sidebar
with st.sidebar:
    st.header("📊 Dashboard")

    stats = get_database_stats()

    st.metric("Total Revenue", f"${stats['total_revenue']:,.2f}")
    st.metric("Total Sales", stats['total_sales'])
    st.metric("Avg Sale", f"${stats['avg_sale']:,.2f}")
    st.metric("Customers", stats['unique_customers'])

    st.divider()

    st.header("💡 Sample Queries")
    if st.button("Show sales by region"):
        st.session_state.messages.append({"role": "user", "content": "Show sales by region"})
        st.rerun()

    if st.button("Get database statistics"):
        st.session_state.messages.append({"role": "user", "content": "Get database statistics"})
        st.rerun()

    if st.button("Show top products"):
        st.session_state.messages.append({"role": "user", "content": "What are the top products?"})
        st.rerun()

    st.divider()

    if st.button("📋 Create Support Ticket"):
        st.session_state.show_ticket_form = True
        st.rerun()

# Main content
col1, col2 = st.columns([2, 1])

with col1:
    # Chat display
    for message in st.session_state.messages:
        if message["role"] == "user":
            with st.chat_message("user"):
                st.write(message["content"])
        else:
            with st.chat_message("assistant"):
                st.write(message["content"])

    # Support ticket form
    if st.session_state.show_ticket_form:
        with st.form("ticket_form"):
            st.subheader("Create Support Ticket")
            title = st.text_input("Title")
            description = st.text_area("Description")
            priority = st.selectbox("Priority", ["Low", "Medium", "High", "Critical"])

            col1, col2 = st.columns(2)
            with col1:
                submit = st.form_submit_button("Create")
            with col2:
                cancel = st.form_submit_button("Cancel")

            if submit and title and description:
                result = create_support_ticket(title, description, priority)
                if result["success"]:
                    st.success(result["message"])
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": result["message"]
                    })
                st.session_state.show_ticket_form = False
                st.rerun()

            if cancel:
                st.session_state.show_ticket_form = False
                st.rerun()

    # User input
    if user_input := st.chat_input("Ask about your data..."):
        st.session_state.messages.append({"role": "user", "content": user_input})

        # Show user message immediately
        with st.chat_message("user"):
            st.write(user_input)

        # Get AI response
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                response = get_ai_response(user_input)
                st.write(response)

        st.session_state.messages.append({"role": "assistant", "content": response})
        st.rerun()

with col2:
    st.header("📈 Visualizations")

    # Simple chart
    try:
        df = pd.read_sql_query(
            "SELECT region, SUM(revenue) as total FROM sales GROUP BY region",
            conn
        )
        if not df.empty:
            fig = px.pie(df, values='total', names='region', title='Revenue by Region')
            st.plotly_chart(fig, use_container_width=True)
    except:
        st.info("Charts will appear after queries")

st.divider()
st.caption("🔒 Safe SQL operations only | 🎫 Support system | 📊 Real-time analytics")

print("✅ Application loaded successfully")