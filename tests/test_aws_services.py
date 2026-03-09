#!/usr/bin/env python3
"""
AWS Service Integration Test
Tests real connectivity to all AWS services used by CivicBridge AI
"""
import os
import json
import boto3
from datetime import datetime

def test_bedrock():
    """Test Amazon Bedrock (Claude) integration"""
    print("\n=== Testing Amazon Bedrock ===")
    try:
        client = boto3.client("bedrock-runtime", region_name="us-east-1")
        
        # Test with a simple prompt
        body = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 100,
            "temperature": 0.2,
            "system": "You are a helpful assistant.",
            "messages": [{"role": "user", "content": "Say 'Hello from Bedrock' in exactly 3 words."}],
        })
        
        response = client.invoke_model(
            modelId="anthropic.claude-3-sonnet-20240229-v1:0",
            contentType="application/json",
            accept="application/json",
            body=body,
        )
        
        result = json.loads(response["body"].read())
        text = result.get("content", [{}])[0].get("text", "")
        
        print(f"✅ Bedrock Response: {text}")
        print(f"✅ Model: anthropic.claude-3-sonnet-20240229-v1:0")
        return True
    except Exception as e:
        print(f"❌ Bedrock Error: {e}")
        return False

def test_dynamodb():
    """Test DynamoDB connectivity"""
    print("\n=== Testing DynamoDB ===")
    try:
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        
        # List tables
        client = boto3.client("dynamodb", region_name="us-east-1")
        tables = client.list_tables()
        
        print(f"✅ DynamoDB Connected")
        print(f"✅ Available Tables: {tables['TableNames']}")
        
        # Check if CivicBridgeTable exists
        table_name = "CivicBridgeTable"
        if table_name in tables['TableNames']:
            print(f"✅ Table '{table_name}' exists")
        else:
            print(f"⚠️  Table '{table_name}' not found (will use SQLite)")
        
        return True
    except Exception as e:
        print(f"❌ DynamoDB Error: {e}")
        return False

def test_s3():
    """Test S3 connectivity"""
    print("\n=== Testing S3 ===")
    try:
        s3 = boto3.client("s3", region_name="us-east-1")
        
        # List buckets
        buckets = s3.list_buckets()
        bucket_names = [b['Name'] for b in buckets['Buckets']]
        
        print(f"✅ S3 Connected")
        print(f"✅ Available Buckets: {len(bucket_names)}")
        
        # Check if civicbridge-assets exists
        bucket_name = "civicbridge-assets"
        if bucket_name in bucket_names:
            print(f"✅ Bucket '{bucket_name}' exists")
        else:
            print(f"⚠️  Bucket '{bucket_name}' not found")
        
        return True
    except Exception as e:
        print(f"❌ S3 Error: {e}")
        return False

def test_transcribe():
    """Test Amazon Transcribe connectivity"""
    print("\n=== Testing Amazon Transcribe ===")
    try:
        transcribe = boto3.client("transcribe", region_name="us-east-1")
        
        # List transcription jobs (just to verify connectivity)
        jobs = transcribe.list_transcription_jobs(MaxResults=1)
        
        print(f"✅ Transcribe Connected")
        print(f"✅ Service Available")
        return True
    except Exception as e:
        print(f"❌ Transcribe Error: {e}")
        return False

def test_polly():
    """Test Amazon Polly"""
    print("\n=== Testing Amazon Polly ===")
    try:
        polly = boto3.client("polly", region_name="us-east-1")
        
        # Test with simple text
        response = polly.synthesize_speech(
            Text="Hello from CivicBridge AI",
            OutputFormat="mp3",
            VoiceId="Kajal",
            LanguageCode="en-IN",
        )
        
        audio_stream = response.get("AudioStream")
        audio_data = audio_stream.read() if audio_stream else b""
        
        print(f"✅ Polly Response: {len(audio_data)} bytes of audio")
        print(f"✅ Voice: Kajal (en-IN)")
        return True
    except Exception as e:
        print(f"❌ Polly Error: {e}")
        return False

def test_titan_embeddings():
    """Test Amazon Titan Embeddings"""
    print("\n=== Testing Amazon Titan Embeddings ===")
    try:
        client = boto3.client("bedrock-runtime", region_name="us-east-1")
        
        # Test embedding generation
        response = client.invoke_model(
            modelId="amazon.titan-embed-text-v1",
            contentType="application/json",
            accept="application/json",
            body=json.dumps({"inputText": "Test embedding for CivicBridge AI"}),
        )
        
        response_body = json.loads(response["body"].read())
        embedding = response_body.get("embedding", [])
        
        print(f"✅ Titan Embeddings Response: {len(embedding)} dimensions")
        print(f"✅ Model: amazon.titan-embed-text-v1")
        return True
    except Exception as e:
        print(f"❌ Titan Embeddings Error: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("CivicBridge AI - AWS Service Integration Test")
    print("=" * 60)
    
    results = {
        "Bedrock (Claude)": test_bedrock(),
        "DynamoDB": test_dynamodb(),
        "S3": test_s3(),
        "Transcribe": test_transcribe(),
        "Polly": test_polly(),
        "Titan Embeddings": test_titan_embeddings(),
    }
    
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    for service, status in results.items():
        status_icon = "✅" if status else "❌"
        print(f"{status_icon} {service}: {'PASS' if status else 'FAIL'}")
    
    total = len(results)
    passed = sum(results.values())
    
    print(f"\nTotal: {passed}/{total} services operational")
    
    if passed == total:
        print("\n✅ ALL AWS SERVICES OPERATIONAL")
    else:
        print(f"\n⚠️  {total - passed} service(s) need attention")
