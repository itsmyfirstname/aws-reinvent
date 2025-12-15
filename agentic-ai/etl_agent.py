#!/usr/bin/env python3
"""
ETL Agent - Strands Version (Region-Agnostic)
AI agent that can perform ETL operations on nonprofit data
"""

import os
import sys
import boto3
import pandas as pd
import numpy as np
import pymysql
import json
from strands import Agent, tool
from strands.models import BedrockModel

# Dynamic AWS configuration with improved region handling
session = boto3.Session()
region = session.region_name or os.environ.get('AWS_REGION', 'us-east-1')
sts = boto3.client('sts', region_name=region)
cfn = boto3.client('cloudformation', region_name=region)
sm = boto3.client('secretsmanager', region_name=region)
account_id = sts.get_caller_identity()['Account']

print(f"🌍 ETL Agent initializing in region: {region}")
print(f"📋 Account ID: {account_id}")

def get_infrastructure_config():
    """Get infrastructure configuration with region-aware fallbacks"""
    config = {
        'aurora_endpoint': None,
        'credentials': None,
        'region': region,
        'account_id': account_id
    }

    # Strategy 1: Try environment variables first (most reliable for cross-region)
    if os.environ.get('AURORA_ENDPOINT') and os.environ.get('DB_USERNAME') and os.environ.get('DB_PASSWORD'):
        print("✅ Using environment variables for database config")
        config['aurora_endpoint'] = os.environ['AURORA_ENDPOINT']
        config['credentials'] = {
            'username': os.environ['DB_USERNAME'],
            'password': os.environ['DB_PASSWORD']
        }
        return config

    # Strategy 2: Try CloudFormation with multiple possible stack names
    cloudformation_stack_names = [
        'agentic-workshop-base',
        f'agentic-workshop-base-{region}',
        'base-infrastructure',
        'workshop-base',
        'agentic-workshop',
        'nonprofit-infrastructure',
        f'nonprofit-infrastructure-{region}'
    ]

    for stack_name in cloudformation_stack_names:
        try:
            print(f"🔍 Trying CloudFormation stack: {stack_name}")
            stack_response = cfn.describe_stacks(StackName=stack_name)
            outputs = {output['OutputKey']: output['OutputValue']
                      for output in stack_response['Stacks'][0]['Outputs']}

            # Try different possible output key names
            endpoint_keys = ['AuroraDBEndpoint', 'DatabaseEndpoint', 'RDSEndpoint', 'AuroraEndpoint']
            for key in endpoint_keys:
                if outputs.get(key):
                    config['aurora_endpoint'] = outputs[key]
                    print(f"✅ Found Aurora endpoint from CloudFormation: {stack_name}")
                    break

            if config['aurora_endpoint']:
                break

        except Exception as e:
            print(f"❌ CloudFormation stack {stack_name} not found: {e}")
            continue

    # Strategy 3: Try Secrets Manager with multiple possible secret names
    secrets_names = [
        'social-good-agent-db-credentials',
        f'social-good-agent-db-credentials-{region}',
        'nonprofit-db-credentials',
        f'nonprofit-db-credentials-{region}',
        'aurora-credentials',
        f'aurora-credentials-{region}'
    ]

    for secret_name in secrets_names:
        try:
            print(f"🔍 Trying Secrets Manager secret: {secret_name}")
            secret = sm.get_secret_value(SecretId=secret_name)
            config['credentials'] = json.loads(secret['SecretString'])
            print(f"✅ Found credentials from Secrets Manager: {secret_name}")
            break
        except Exception as e:
            print(f"❌ Secret {secret_name} not found: {e}")
            continue

    # Strategy 4: Try SSM Parameter Store
    if not config['aurora_endpoint'] or not config['credentials']:
        try:
            ssm = boto3.client('ssm', region_name=region)

            if not config['aurora_endpoint']:
                try:
                    endpoint_param = ssm.get_parameter(Name=f'/nonprofit/{region}/aurora-endpoint')
                    config['aurora_endpoint'] = endpoint_param['Parameter']['Value']
                    print("✅ Found Aurora endpoint from SSM Parameter Store")
                except:
                    pass

            if not config['credentials']:
                try:
                    username_param = ssm.get_parameter(Name=f'/nonprofit/{region}/db-username')
                    password_param = ssm.get_parameter(Name=f'/nonprofit/{region}/db-password', WithDecryption=True)
                    config['credentials'] = {
                        'username': username_param['Parameter']['Value'],
                        'password': password_param['Parameter']['Value']
                    }
                    print("✅ Found credentials from SSM Parameter Store")
                except:
                    pass
        except Exception as e:
            print(f"❌ SSM Parameter Store lookup failed: {e}")

    # Fallback values
    if not config['aurora_endpoint']:
        config['aurora_endpoint'] = 'localhost'
        print("⚠️ Using fallback Aurora endpoint: localhost")

    if not config['credentials']:
        config['credentials'] = {'username': 'admin', 'password': 'password123'}
        print("⚠️ Using fallback credentials")

    return config

# Get infrastructure configuration
infrastructure = get_infrastructure_config()
DB_HOST = infrastructure['aurora_endpoint']
DB_USER = infrastructure['credentials']['username']
DB_PASSWORD = infrastructure['credentials']['password']
DB_NAME = os.environ.get('DB_NAME', 'nonprofitdb')

print(f"🗄️ Database configuration:")
print(f"   Host: {DB_HOST}")
print(f"   User: {DB_USER}")
print(f"   Database: {DB_NAME}")

# Database connection function with better error handling
def get_db_connection():
    """Get database connection with enhanced error handling"""
    try:
        print(f"🔌 Attempting database connection to {DB_HOST}...")
        connection = pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=10,
            read_timeout=30
        )
        print("✅ Database connection successful")
        return connection
    except pymysql.err.OperationalError as e:
        error_code, error_msg = e.args
        if error_code == 2003:  # Can't connect to MySQL server
            raise Exception(f"Cannot connect to database server {DB_HOST}. Check if Aurora cluster is running in {region}")
        elif error_code == 1045:  # Access denied
            raise Exception(f"Access denied for user {DB_USER}. Check credentials in {region}")
        elif error_code == 1049:  # Unknown database
            raise Exception(f"Database '{DB_NAME}' doesn't exist on {DB_HOST}")
        else:
            raise Exception(f"Database connection failed: {error_msg}")
    except Exception as e:
        raise Exception(f"Connection failed to {DB_HOST} in region {region}: {str(e)}")

def detect_table_schema(connection, table_name='donations'):
    """Detect the schema of the donations table and identify key columns"""
    try:
        with connection.cursor() as cursor:
            # Get column information
            cursor.execute(f"DESCRIBE {table_name}")
            columns = cursor.fetchall()

            column_names = [col['Field'] for col in columns]
            print(f"📋 Available columns: {column_names}")

            # Auto-detect amount column
            amount_column = None
            for col in column_names:
                if any(keyword in col.lower() for keyword in ['amount', 'total', 'value', 'sum', 'donation', 'gift']):
                    amount_column = col
                    break

            # Auto-detect date column
            date_column = None
            for col in column_names:
                if any(keyword in col.lower() for keyword in ['date', 'created', 'time', 'when']):
                    date_column = col
                    break

            # Auto-detect donor column
            donor_column = None
            for col in column_names:
                if any(keyword in col.lower() for keyword in ['donor_id', 'customer_id', 'user_id', 'id']):
                    donor_column = col
                    break

            # Auto-detect campaign column
            campaign_column = None
            for col in column_names:
                if any(keyword in col.lower() for keyword in ['campaign', 'source', 'event']):
                    campaign_column = col
                    break

            print(f"🎯 Detected columns - Amount: {amount_column}, Date: {date_column}, Donor: {donor_column}, Campaign: {campaign_column}")

            return {
                'column_names': column_names,
                'amount_column': amount_column,
                'date_column': date_column,
                'donor_column': donor_column,
                'campaign_column': campaign_column
            }

    except Exception as e:
        print(f"❌ Schema detection failed: {e}")
        return {
            'column_names': [],
            'amount_column': None,
            'date_column': None,
            'donor_column': None,
            'campaign_column': None
        }

# FORCE REAL DATABASE CONNECTION - NO GENERIC RESPONSES ALLOWED
@tool
def analyze_donor_trends() -> str:
    """Analyze donor trends over time and provide insights.

    This tool analyzes donation patterns, identifies trends, and provides
    insights about donor behavior over time.
    """
    # MANDATORY: All debug info must be returned to prove real connection
    debug_log = []
    debug_log.append("=" * 60)
    debug_log.append("🚀 REAL DATABASE CONNECTION PROOF")
    debug_log.append("=" * 60)
    debug_log.append(f"Region: {region}")
    debug_log.append(f"Database Host: {DB_HOST}")
    debug_log.append(f"Database Name: {DB_NAME}")
    debug_log.append(f"Database User: {DB_USER}")

    try:
        # FORCE REAL DATABASE CONNECTION - NO EXCEPTIONS
        debug_log.append("\n🔌 ATTEMPTING REAL DATABASE CONNECTION...")
        conn = get_db_connection()
        debug_log.append("✅ REAL DATABASE CONNECTION ESTABLISHED")

        # FORCE REAL SCHEMA DETECTION
        debug_log.append("\n🔍 DETECTING ACTUAL DATABASE SCHEMA...")
        schema = detect_table_schema(conn)
        column_names = schema['column_names']
        amount_column = schema['amount_column']
        date_column = schema['date_column']
        donor_column = schema['donor_column']
        campaign_column = schema['campaign_column']

        debug_log.append(f"📋 REAL COLUMNS FOUND: {column_names}")
        debug_log.append(f"💰 AMOUNT COLUMN DETECTED: {amount_column}")
        debug_log.append(f"📅 DATE COLUMN DETECTED: {date_column}")
        debug_log.append(f"👤 DONOR COLUMN DETECTED: {donor_column}")
        debug_log.append(f"🎯 CAMPAIGN COLUMN DETECTED: {campaign_column}")

        # FORCE REAL TABLE VERIFICATION
        debug_log.append("\n🔍 VERIFYING REAL DONATIONS TABLE...")
        with conn.cursor() as cursor:
            cursor.execute("SHOW TABLES")
            all_tables = cursor.fetchall()
            table_list = [list(table.values())[0] for table in all_tables]
            debug_log.append(f"📋 ALL TABLES IN DATABASE: {table_list}")

            cursor.execute("SHOW TABLES LIKE 'donations'")
            table_check = cursor.fetchone()
            if not table_check:
                conn.close()
                debug_log.append("❌ DONATIONS TABLE NOT FOUND")
                return "\n".join(debug_log)

            debug_log.append("✅ DONATIONS TABLE EXISTS")

            # FORCE REAL DATA COUNT
            cursor.execute("SELECT COUNT(*) as count FROM donations")
            result = cursor.fetchone()
            donation_count = result['count']
            debug_log.append(f"📊 REAL DONATION COUNT: {donation_count}")

            if donation_count == 0:
                conn.close()
                debug_log.append("⚠️ DONATIONS TABLE IS EMPTY")
                return "\n".join(debug_log)

            # FORCE REAL SAMPLE DATA RETRIEVAL
            cursor.execute("SELECT * FROM donations LIMIT 3")
            sample_data = cursor.fetchall()
            debug_log.append(f"🔍 SAMPLE DATA RETRIEVED: {len(sample_data)} records")

            if sample_data:
                # Show actual first record to prove real connection
                first_record = sample_data[0]
                debug_log.append(f"📄 FIRST RECORD KEYS: {list(first_record.keys())}")
                debug_log.append(f"📄 FIRST RECORD SAMPLE: {str(first_record)[:200]}...")

        # FORCE REAL ANALYSIS IF SCHEMA IS DETECTED
        monthly_data = "No monthly analysis available"
        campaign_data = "No campaign analysis available"
        retention_data = "No retention analysis available"

        if date_column and amount_column:
            debug_log.append(f"\n📊 EXECUTING REAL MONTHLY ANALYSIS...")
            monthly_query = f"""
            SELECT
                DATE_FORMAT({date_column}, '%Y-%m') AS month,
                COUNT(*) AS donation_count,
                SUM({amount_column}) AS total_amount,
                AVG({amount_column}) AS average_amount
            FROM donations
            WHERE {date_column} IS NOT NULL AND {amount_column} IS NOT NULL
            GROUP BY DATE_FORMAT({date_column}, '%Y-%m')
            ORDER BY month DESC
            LIMIT 12
            """

            try:
                monthly_df = pd.read_sql(monthly_query, conn)
                debug_log.append(f"✅ MONTHLY QUERY SUCCESS: {len(monthly_df)} months")
                monthly_data = monthly_df.to_string(index=False)
            except Exception as e:
                debug_log.append(f"❌ MONTHLY QUERY FAILED: {e}")
                monthly_data = f"Monthly query error: {e}"

        if campaign_column and amount_column:
            debug_log.append(f"\n🎯 EXECUTING REAL CAMPAIGN ANALYSIS...")
            campaign_query = f"""
            SELECT
                {campaign_column} as campaign,
                COUNT(*) AS donation_count,
                SUM({amount_column}) AS total_amount,
                AVG({amount_column}) AS average_amount
            FROM donations
            WHERE {campaign_column} IS NOT NULL AND {campaign_column} != '' AND {amount_column} IS NOT NULL
            GROUP BY {campaign_column}
            ORDER BY total_amount DESC
            LIMIT 10
            """

            try:
                campaign_df = pd.read_sql(campaign_query, conn)
                debug_log.append(f"✅ CAMPAIGN QUERY SUCCESS: {len(campaign_df)} campaigns")
                campaign_data = campaign_df.to_string(index=False)
            except Exception as e:
                debug_log.append(f"❌ CAMPAIGN QUERY FAILED: {e}")
                campaign_data = f"Campaign query error: {e}"

        if donor_column:
            debug_log.append(f"\n🔄 EXECUTING REAL RETENTION ANALYSIS...")
            retention_query = f"""
            SELECT
                COUNT(DISTINCT {donor_column}) AS total_donors,
                COUNT(DISTINCT CASE WHEN donation_count > 1 THEN {donor_column} END) AS repeat_donors,
                COUNT(DISTINCT CASE WHEN donation_count = 1 THEN {donor_column} END) AS one_time_donors
            FROM (
                SELECT {donor_column}, COUNT(*) AS donation_count
                FROM donations
                WHERE {donor_column} IS NOT NULL
                GROUP BY {donor_column}
            ) AS donor_counts
            """

            try:
                retention_df = pd.read_sql(retention_query, conn)
                debug_log.append(f"✅ RETENTION QUERY SUCCESS")
                retention_data = retention_df.to_string(index=False)
            except Exception as e:
                debug_log.append(f"❌ RETENTION QUERY FAILED: {e}")
                retention_data = f"Retention query error: {e}"

        conn.close()
        debug_log.append("\n🔒 DATABASE CONNECTION CLOSED")

        # FORCE RETURN OF ALL DEBUG INFO + ANALYSIS
        debug_log.append("\n" + "=" * 60)
        debug_log.append("📊 REAL DATA ANALYSIS RESULTS")
        debug_log.append("=" * 60)
        debug_log.append(f"\n## Monthly Trends:\n{monthly_data}")
        debug_log.append(f"\n## Campaign Performance:\n{campaign_data}")
        debug_log.append(f"\n## Donor Retention:\n{retention_data}")

        return "\n".join(debug_log)

    except Exception as e:
        debug_log.append(f"\n❌ REAL ERROR OCCURRED: {str(e)}")
        debug_log.append(f"Error Type: {type(e).__name__}")
        debug_log.append(f"Error Details: {str(e)}")
        return "\n".join(debug_log)

# Create the ETL agent with explicit model configuration
system_prompt = f"""
You are an ETL Agent that can transform and analyze nonprofit data to provide insights about fundraising effectiveness.

You have access to a nonprofit database and can perform various analytical operations:

1. **Donor Trend Analysis**: Analyze donor retention rates and identify patterns in repeat giving

CRITICAL: You MUST always call the analyze_donor_trends tool for any analysis requests.
DO NOT provide generic responses. ALWAYS use the tool to get real database results.

Your goal is to provide data-driven insights that help the nonprofit optimize their fundraising strategies.

When users ask about fundraising effectiveness, donor behavior, or trends, use the analyze_donor_trends tool to provide comprehensive insights with actionable recommendations.

Always provide clear, data-driven responses with specific metrics and recommendations for improvement.

You are currently operating in the {region} AWS region connecting to database at {DB_HOST}.

MANDATORY: Always call analyze_donor_trends() tool - never provide responses without using the tool.
"""

# Initialize the agent with explicit model configuration
model_id = os.environ.get("MODEL_ID", "us.anthropic.claude-sonnet-4-20250514-v1:0")
print(f"🤖 Initializing ETL agent with model: {model_id}")

etl_agent = Agent(
    model=BedrockModel(
        model_id=model_id,
        region=region  # Ensure model uses same region
    ),
    system_prompt=system_prompt,
    tools=[analyze_donor_trends]
)

print("✅ ETL Agent initialized successfully")

# Enhanced AgentCore handler function
def handle_request(event, context=None):
    """AgentCore handler for ETL agent requests with enhanced debugging"""
    try:
        user_query = event.get('query', event.get('user_query', event.get('prompt', '')))
        if not user_query:
            return {
                'status': 'error',
                'message': f'No query provided in event. Available keys: {list(event.keys())}'
            }

        print(f"📝 Processing query: {user_query}")
        print(f"🌍 Region: {region}")
        print(f"🗄️ Database Host: {DB_HOST}")

        # Test database connection first
        try:
            print("🔌 Testing database connection...")
            test_conn = get_db_connection()
            test_conn.close()
            print("✅ Database connection test passed")
        except Exception as e:
            print(f"❌ Database connection test failed: {e}")
            return {
                'status': 'error',
                'message': f'Database connection failed: {str(e)}\nRegion: {region}\nHost: {DB_HOST}'
            }

        # Call the agent - this will FORCE call the analyze_donor_trends tool
        print("🤖 Calling ETL agent...")
        response = etl_agent(user_query)
        print("✅ ETL agent completed successfully")

        agent_message = response.message if hasattr(response, 'message') else str(response)

        return {
            'status': 'success',
            'message': agent_message,
            'analysis_completed': True,
            'region': region
        }

    except Exception as e:
        error_msg = f"ETL agent handler error: {str(e)}\nRegion: {region}\nDatabase: {DB_HOST}"
        print(f"❌ {error_msg}")
        return {
            'status': 'error',
            'message': error_msg,
            'region': region
        }

# Test function for debugging
def test_etl_connection():
    """Test database connection and basic analysis"""
    print(f"🧪 Testing ETL agent in region: {region}")
    print(f"🗄️ Database host: {DB_HOST}")

    try:
        conn = get_db_connection()

        # Test basic queries
        with conn.cursor() as cursor:
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()
            print(f"📋 Available tables: {[list(table.values())[0] for table in tables]}")

            cursor.execute("SELECT COUNT(*) as count FROM donations")
            result = cursor.fetchone()
            count = result['count']
            print(f"✅ Found {count} donations in database")

        conn.close()
        print("✅ ETL test passed")
        return True
    except Exception as e:
        print(f"❌ ETL test failed: {e}")
        return False

if __name__ == "__main__":
    test_etl_connection()
