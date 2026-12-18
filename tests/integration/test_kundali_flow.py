from httpx import AsyncClient


async def _register_and_headers(client: AsyncClient, email: str) -> dict[str, str]:
    response = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123"},
    )
    assert response.status_code == 201
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_minimal_profile_kundali_rectification_and_confirm(client: AsyncClient) -> None:
    headers_a = await _register_and_headers(client, "native@example.com")
    headers_b = await _register_and_headers(client, "other@example.com")

    # 1. Place search endpoint
    place_res = await client.get("/api/places/search?q=Ahmedabad", headers=headers_a)
    assert place_res.status_code == 200
    assert len(place_res.json()) >= 1

    # 2. Create birth profile with minimum required details (auto-resolves lat/lon/timezone)
    profile_res = await client.post(
        "/api/profiles",
        headers=headers_a,
        json={
            "name": "Aarav",
            "birth_date": "1995-06-15",
            "birth_time": "14:30:00",
            "place_name": "Ahmedabad",
        },
    )
    assert profile_res.status_code == 201
    profile = profile_res.json()
    assert profile["timezone_offset"] == 5.5
    assert 22.0 < profile["latitude"] < 24.0
    profile_id = profile["id"]

    # 3. Generate initial Kundali chart + summary
    session_res = await client.post(
        "/api/kundali/sessions",
        headers=headers_a,
        json={"profile_id": profile_id, "uncertainty_minutes": 45},
    )
    assert session_res.status_code == 201
    session = session_res.json()
    session_id = session["id"]
    assert session["iteration"] == 1
    assert session["status"] == "rectifying"
    assert len(session["chart"]["planets"]) == 9
    assert len(session["summary"]["testable_past_events"]) >= 1
    assert len(session["messages"]) == 1

    # Refresh summary endpoint preserves iteration and messages
    refresh_res = await client.post(
        f"/api/kundali/sessions/{session_id}/refresh",
        headers=headers_a,
    )
    assert refresh_res.status_code == 200
    assert refresh_res.json()["iteration"] == 1

    # Cross-user isolation
    forbidden = await client.get(f"/api/kundali/sessions/{session_id}", headers=headers_b)
    assert forbidden.status_code == 404

    # 3b. User asks about profession, education stream & love/arranged marriage
    topic_res = await client.post(
        f"/api/kundali/sessions/{session_id}/chat",
        headers=headers_a,
        json={"message": "What does my current Kundali say about profession and marriage?"},
    )
    assert topic_res.status_code == 200
    topic_session = topic_res.json()
    assert topic_session["iteration"] == 1
    assert topic_session["total_shift_minutes"] == 0
    topic_reply = topic_session["messages"][-1]["content"]
    assert "House 10" in topic_reply
    assert "House 7" in topic_reply
    assert "Love vs Arranged:" in topic_reply
    assert "Likely Marriage Year Windows:" in topic_reply
    assert "Navamsa (D9)" in topic_reply
    assert "**" not in topic_reply

    edu_res = await client.post(
        f"/api/kundali/sessions/{session_id}/chat",
        headers=headers_a,
        json={"message": "Which education stream fits my chart?"},
    )
    assert edu_res.status_code == 200
    assert edu_res.json()["iteration"] == 1
    assert "Likely Education Stream:" in edu_res.json()["messages"][-1]["content"]

    # 3c. User asks about a specific year for marriage -> replies with year Dashas, no shift
    year_res = await client.post(
        f"/api/kundali/sessions/{session_id}/chat",
        headers=headers_a,
        json={"message": "Will marriage happen in 2027?"},
    )
    assert year_res.status_code == 200
    year_session = year_res.json()
    assert year_session["iteration"] == 1
    assert year_session["total_shift_minutes"] == 0
    year_reply = year_session["messages"][-1]["content"]
    assert "Year 2027 Analysis" in year_reply
    assert "Mahadasha in 2027" in year_reply
    assert "**" not in year_reply

    # 4. User reports summary is not right -> AI asks questions and shifts/recomputes chart
    chat_res = await client.post(
        f"/api/kundali/sessions/{session_id}/chat",
        headers=headers_a,
        json={"message": "This summary is not right, past events don't match my career."},
    )
    assert chat_res.status_code == 200
    updated = chat_res.json()
    assert updated["iteration"] == 2
    assert updated["total_shift_minutes"] != 0
    assert len(updated["messages"]) == 9
    assert len(updated["messages"][-1]["follow_up_questions"]) >= 1

    # 5. User says half right and requests explicit shift
    chat_res_2 = await client.post(
        f"/api/kundali/sessions/{session_id}/chat",
        headers=headers_a,
        json={"message": "It is half right, please try 15 minutes earlier."},
    )
    assert chat_res_2.status_code == 200
    updated_2 = chat_res_2.json()
    assert updated_2["iteration"] == 3

    # 6. User confirms rectified chart -> saved back to birth profile
    confirm_res = await client.post(
        f"/api/kundali/sessions/{session_id}/confirm",
        headers=headers_a,
    )
    assert confirm_res.status_code == 200
    confirmed = confirm_res.json()
    assert confirmed["status"] == "confirmed"

    refetched_profile = await client.get(f"/api/profiles/{profile_id}", headers=headers_a)
    assert refetched_profile.status_code == 200
    assert refetched_profile.json()["birth_time"] == confirmed["current_birth_time"]
