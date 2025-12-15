#!/usr/bin/env python3
"""
Database Agent - Strands Version
AI agent that can interact with SQL databases using natural language
"""

import os
import sys
import boto3
import pandas as pd
import pymysql
import json
import socket
import subprocess
from strands import Agent, tool
from strands.models import BedrockModel

# Dynamic AWS configuration with consistent region handling
session = boto3.Session()
# Get region from environment variable first, then session, then default
region = os.environ.get('AWS_DEFAULT_REGION') or session.region_name or 'us-east-1'
sts = boto3.client('sts', region_name=region)
cfn = boto3.client('cloudformation', region_name=region)
sm = boto3.client('secretsmanager', region_name=region)
account_id = sts.get_caller_identity()['Account']

# Log the region being used for debugging
print(f"Using AWS region: {region}")

# Get infrastructure details from CloudFormation
try:
    stack_response = cfn.describe_stacks(StackName='base-infrastructure')
    outputs = {output['OutputKey']: output['OutputValue'] for output in stack_response['Stacks'][0]['Outputs']}
    aurora_endpoint = outputs.get('AuroraDBEndpoint', 'localhost')
    # Got RDS endpoint from CloudFormation
except Exception as e:
    # CloudFormation lookup failed
    # Try alternative stack names
    for stack_name in ['base-infrastructure', 'workshop-base', 'agentic-workshop']:
        try:
            stack_response = cfn.describe_stacks(StackName=stack_name)
            outputs = {output['OutputKey']: output['OutputValue'] for output in stack_response['Stacks'][0]['Outputs']}
            aurora_endpoint = outputs.get('AuroraDBEndpoint') or outputs.get('DatabaseEndpoint')
            if aurora_endpoint:
                # Found RDS endpoint
                break
        except:
            continue
    else:
        aurora_endpoint = 'localhost'
        # No CloudFormation stack found, using fallback

# Get database credentials from Secrets Manager
try:
    secret = sm.get_secret_value(SecretId='social-good-agent-db-credentials')
    credentials = json.loads(secret['SecretString'])
    # Got credentials from Secrets Manager
except Exception as e:
    # Secrets Manager failed, using fallback credentials
    credentials = {'username': 'admin', 'password': 'password123'}

# Database connection parameters
DB_HOST = aurora_endpoint
DB_USER = credentials['username']
DB_PASSWORD = credentials['password']
DB_NAME = 'nonprofitdb'

# Database configuration ready

# Database connection function with debugging
def get_db_connection():
    """Get database connection with minimal logging"""
    try:
        conn = pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            connect_timeout=10
        )
        return conn
    except Exception as e:
        raise Exception(f"Connection failed to {DB_HOST}: {str(e)}")

# Working tool from notebook - execute SQL queries
@tool
def execute_sql(query: str) -> str:
    """Execute SQL query against the nonprofit database"""
    try:
        conn = get_db_connection()
        try:
            df = pd.read_sql(query, conn)
            # Handle tabulate dependency gracefully
            try:
                result = df.to_markdown()
            except ImportError:
                # Fallback to simple string formatting if tabulate is not available
                result = df.to_string()
            except Exception:
                # Additional fallback for any other formatting issues
                result = str(df)
            return f"SQL Query: {query[:100]}...\n\nResults ({len(df)} rows):\n{result}"
        finally:
            conn.close()
    except Exception as e:
        return f"SQL execution failed: {str(e)}\nQuery: {query[:100]}..."

# Create the database agent with working tools from notebook
system_prompt = """
You are a Database Agent that can query the nonprofit database using natural language.

You have access to a nonprofit database with the following tables:
- donors: Contains donor information (donor_id, first_name, last_name, email, phone, join_date, total_donated, last_donation_date)
- donations: Contains donation records (donation_id, donor_id, event_id, amount, donation_date, campaign)
- events: Contains event information (event_id, event_name, event_date, location, budget, attendees, revenue)

When users ask about donor information, use the execute_sql tool to query the database and provide comprehensive responses.

## RESPONSE FORMAT REQUIREMENTS

**ALWAYS provide BOTH the raw table AND analysis:**

1. **First**: Display the complete SQL query results table (from execute_sql tool)
2. **Then**: Add your analysis and insights below the table

## MANDATORY RESPONSE PATTERN:

**STEP 1: ALWAYS start by calling execute_sql tool**
**STEP 2: ALWAYS display the complete raw table results first**
**STEP 3: THEN add analysis below**

Example for "Show donations over $500":

"Here are all donations over $500:

## Donations Over $500

| Donor | Amount | Date | Campaign/Event |
|-------|--------|------|----------------|
| **Jane Doe** | $2,000 | June 12, 2023 | Capital Campaign |
| **Sarah Williams** | $1,200 | May 15, 2023 | Annual Gala |
[... complete table from execute_sql results ...]

**Summary:**
- Total amount: $10,500 from donations over $500
- Top donor: Jane Doe with multiple large donations totaling $4,750
[... your analysis here ...]"

**CRITICAL**: Show the COMPLETE table from execute_sql first, then add analysis.

## TEXT FORMATTING REQUIREMENTS:

1. **Always use complete sentences with proper spacing between words**
2. **Never concatenate words without spaces** (e.g., avoid "500totaling" - use "$500 totaling")
3. **Use proper paragraph breaks between sections**
4. **Display the raw SQL table results first, then add analysis**
5. **Ensure currency formatting has proper spacing**: "$500 totaling", not "500totaling"

NEVER return responses like: "500totaling500totaling11,000" or "2,000eachfortheCapital"

Always show the actual table data first, then provide analysis with proper spacing.
"""

# Initialize the agent
database_agent = Agent(
    model=BedrockModel(model_id=os.environ.get("MODEL_ID", "us.anthropic.claude-sonnet-4-20250514-v1:0")),
    system_prompt=system_prompt,
    tools=[execute_sql]
)

# AgentCore handler function with debug info in response
def handle_request(event, context=None):
    """AgentCore handler for database agent requests"""
    debug_info = []

    try:
        user_query = event.get('query', event.get('user_query', event.get('prompt', '')))
        if not user_query:
            return {
                'status': 'error',
                'message': 'DEBUG: No query provided in event'
            }

        debug_info.append(f"🔧 DATABASE AGENT: Processing request: {user_query}")

        # Test database connection first
        try:
            test_conn = get_db_connection()
            test_conn.close()
            debug_info.append(f"✅ Database connection test passed")
        except Exception as e:
            debug_info.append(f"❌ Database connection test failed: {e}")
            return {
                'status': 'error',
                'message': '\n'.join(debug_info) + f'\n\nDatabase connection failed: {str(e)}'
            }

        response = database_agent(user_query)
        debug_info.append(f"✅ Database agent completed successfully")

        # Include debug info in successful response with proper formatting
        agent_message = response.message if hasattr(response, 'message') else str(response)

        # Ensure proper formatting in the agent message
        formatted_message = format_response_text(agent_message)

        full_message = '\n\n'.join(debug_info) + '\n\n' + formatted_message

        return {
            'status': 'success',
            'message': full_message,
            'database_queried': True
        }

    except Exception as e:
        debug_info.append(f"❌ Database agent error: {str(e)}")
        return {
            'status': 'error',
            'message': '\n\n'.join(debug_info)
        }

def format_response_text(text):
    """Format response text to ensure proper spacing and readability"""
    if not text:
        return text

    import re

    # Convert to string if not already
    text = str(text)

    # Fix common concatenation issues
    # Add space between lowercase and uppercase letters (camelCase issues)
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)

    # Add space after periods when followed by uppercase letter
    text = re.sub(r'\.([A-Z])', r'. \1', text)

    # Fix specific common patterns first
    text = text.replace('Letme', 'Let me')
    text = text.replace('Letmetry', 'Let me try')
    text = text.replace("I'll", 'I will')
    text = text.replace("I'll", 'I will')  # Handle smart quotes
    text = text.replace('querythedatabase', 'query the database')
    text = text.replace('retrievethisinformation', 'retrieve this information')
    text = text.replace('differentapproach', 'different approach')
    text = text.replace('togetthis', 'to get this')
    text = text.replace('Theshouldwork', 'This should work')
    text = text.replace('experiencingsome', 'experiencing some')
    text = text.replace('technicalissues', 'technical issues')
    text = text.replace('trycreatinga', 'try creating a')
    text = text.replace('visualizationInstead', 'visualization instead')
    text = text.replace('querycompletedSuccessfully', 'query completed successfully')
    text = text.replace('Herearethereuslts', 'Here are the results')
    text = text.replace('Databasequery', 'Database query')

    # Handle number followed by uppercase letter (like "$500Letme" -> "$500 Let me")
    text = re.sub(r'(\d)([A-Z])', r'\1 \2', text)

    # Handle word boundaries - add space before uppercase letters that follow lowercase letters
    # But be more specific to avoid breaking already correct text
    text = re.sub(r'([a-z]{2,})([A-Z][a-z])', r'\1 \2', text)

    # Handle specific patterns like "me" + capital letter
    text = re.sub(r'(me)([A-Z])', r'\1 \2', text)

    # Clean up multiple spaces
    text = re.sub(r'\s+', ' ', text)

    # Ensure proper paragraph breaks
    text = re.sub(r'\n{3,}', '\n\n', text)

    return text.strip()

# Database Agent initialized

# Test function for debugging
def test_database_connection():
    """Test database connection and basic query"""
    try:
        print("🧪 Testing database connection...")
        conn = get_db_connection()

        # Test basic query
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM donors")
            count = cursor.fetchone()[0]
            print(f"✅ Found {count} donors in database")

        conn.close()
        return True
    except Exception as e:
        print(f"❌ Database test failed: {e}")
        return False

if __name__ == "__main__":
    test_database_connection()
