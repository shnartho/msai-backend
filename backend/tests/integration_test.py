import requests
import json

# API Gateway URL for the signup endpoint
BASE_URL = "https://kze938i9b2.execute-api.eu-west-3.amazonaws.com/prod"
SIGNUP_ENDPOINT = f"{BASE_URL}/signup"

import requests
import json
import time

# API Gateway URL for the signup endpoint
BASE_URL = "https://kze938i9b2.execute-api.eu-west-3.amazonaws.com/prod"
SIGNUP_ENDPOINT = f"{BASE_URL}/signup"

def generate_unique_email(base="testuser"):
    """Generate a unique email using timestamp"""
    timestamp = int(time.time() * 1000)
    return f"{base}_{timestamp}@example.com"

def test_signup_success():
    """Test successful signup with all fields"""
    signup_data = {
        "email": generate_unique_email("success"),
        "password": "TestPassword123!",
        "name": "Test User",
        "address": "123 Test Street, Test City"
    }

    print("Testing successful signup...")
    response = requests.post(SIGNUP_ENDPOINT, json=signup_data, headers={'Content-Type': 'application/json'})

    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")

    assert response.status_code == 200
    assert "Signup successful" in response.json()['message']
    assert 'userSub' in response.json()
    assert response.json()['userConfirmed'] == False
    print("✅ Successful signup test passed!\n")

def test_signup_minimal():
    """Test signup with only required fields"""
    signup_data = {
        "email": generate_unique_email("minimal"),
        "password": "MinimalPass123!"
    }

    print("Testing minimal signup (required fields only)...")
    response = requests.post(SIGNUP_ENDPOINT, json=signup_data, headers={'Content-Type': 'application/json'})

    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")

    assert response.status_code == 200
    assert "Signup successful" in response.json()['message']
    print("✅ Minimal signup test passed!\n")

def test_signup_missing_email():
    """Test signup with missing email"""
    signup_data = {
        "password": "TestPassword123!"
    }

    print("Testing signup with missing email...")
    response = requests.post(SIGNUP_ENDPOINT, json=signup_data, headers={'Content-Type': 'application/json'})

    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")

    assert response.status_code == 400
    assert "required" in response.json()['error'].lower()
    print("✅ Missing email validation test passed!\n")

def test_signup_missing_password():
    """Test signup with missing password"""
    signup_data = {
        "email": generate_unique_email("missingpass")
    }

    print("Testing signup with missing password...")
    response = requests.post(SIGNUP_ENDPOINT, json=signup_data, headers={'Content-Type': 'application/json'})

    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")

    assert response.status_code == 400
    assert "required" in response.json()['error'].lower()
    print("✅ Missing password validation test passed!\n")

def test_signup_duplicate_email():
    """Test signup with duplicate email (should fail)"""
    email = generate_unique_email("duplicate")

    # First signup
    signup_data = {
        "email": email,
        "password": "FirstPass123!"
    }
    response1 = requests.post(SIGNUP_ENDPOINT, json=signup_data, headers={'Content-Type': 'application/json'})
    assert response1.status_code == 200

    # Second signup with same email
    signup_data2 = {
        "email": email,
        "password": "DifferentPass123!"
    }

    print("Testing signup with duplicate email...")
    response = requests.post(SIGNUP_ENDPOINT, json=signup_data2, headers={'Content-Type': 'application/json'})

    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")

    assert response.status_code == 400
    assert "already exists" in response.json()['error']
    print("✅ Duplicate email validation test passed!\n")

def run_all_tests():
    """Run all signup tests"""
    print("=" * 60)
    print("RUNNING SIGNUP ENDPOINT TESTS")
    print("=" * 60)

    try:
        test_signup_success()
        test_signup_minimal()
        test_signup_missing_email()
        test_signup_missing_password()
        test_signup_duplicate_email()

        print("=" * 60)
        print("🎉 ALL TESTS PASSED!")
        print("=" * 60)

    except AssertionError as e:
        print(f"❌ Test failed: {e}")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")

if __name__ == "__main__":
    run_all_tests()
