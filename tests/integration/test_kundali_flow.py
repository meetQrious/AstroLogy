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

    # 3d. Manglik, spiritual status, and open-ended Kundali questions work without shifting
    manglik_res = await client.post(
        f"/api/kundali/sessions/{session_id}/chat",
        headers=headers_a,
        json={"message": "Am I Manglik and what is my spiritual status?"},
    )
    assert manglik_res.status_code == 200
    assert manglik_res.json()["iteration"] == 1
    manglik_reply = manglik_res.json()["messages"][-1]["content"]
    assert "Manglik" in manglik_reply or "Mangal Dosha" in manglik_reply
    assert "Spiritual" in manglik_reply

    open_res = await client.post(
        f"/api/kundali/sessions/{session_id}/chat",
        headers=headers_a,
        json={"message": "What is my strongest planet in this kundali?"},
    )
    assert open_res.status_code == 200
    assert open_res.json()["iteration"] == 1
    assert "didn't recognize" not in open_res.json()["messages"][-1]["content"].lower()

    # 4. User reports past event mismatch -> rectifies UP or DOWN without oscillating
    chat_res = await client.post(
        f"/api/kundali/sessions/{session_id}/chat",
        headers=headers_a,
        json={"message": "Marriage was already done in May 2026 and it is not showing."},
    )
    assert chat_res.status_code == 200
    updated = chat_res.json()
    assert updated["iteration"] == 2
    first_total_shift = updated["total_shift_minutes"]
    assert first_total_shift != 0
    assert len(updated["messages"]) == 13
    assert len(updated["messages"][-1]["follow_up_questions"]) >= 1

    # Second mismatch explores a new unvisited offset rather than bouncing back to 0
    chat_res_neg2 = await client.post(
        f"/api/kundali/sessions/{session_id}/chat",
        headers=headers_a,
        json={"message": "Still not right, try another time."},
    )
    assert chat_res_neg2.status_code == 200
    assert chat_res_neg2.json()["iteration"] == 3
    assert chat_res_neg2.json()["total_shift_minutes"] not in (0, first_total_shift)

    # 5. User says half right and requests explicit shift
    chat_res_2 = await client.post(
        f"/api/kundali/sessions/{session_id}/chat",
        headers=headers_a,
        json={"message": "It is half right, please try 15 minutes earlier."},
    )
    assert chat_res_2.status_code == 200
    updated_2 = chat_res_2.json()
    assert updated_2["iteration"] == 4

    # 6. Batch per-event verification & user notes rectifies and regenerates past events
    verify_res = await client.post(
        f"/api/kundali/sessions/{session_id}/verify-events",
        headers=headers_a,
        json={
            "events": [
                {
                    "period": "2012–2015",
                    "title": "Rahu/Saturn Antardasha",
                    "predicted_text": "Home changes",
                    "status": "correct",
                },
                {
                    "period": "2024–2026",
                    "title": "Rahu/Mercury Antardasha",
                    "predicted_text": "Expenses rising",
                    "status": "incorrect",
                    "user_note": "Actually got married and started a software job in 2025",
                },
            ]
        },
    )
    assert verify_res.status_code == 200
    verified = verify_res.json()
    assert verified["iteration"] == 5
    assert len(verified["summary"]["testable_past_events"]) >= 1
    assert "Past event verification:" in verified["messages"][-2]["content"]

    # When all verified events are marked correct, no extra shift occurs
    all_ok_res = await client.post(
        f"/api/kundali/sessions/{session_id}/verify-events",
        headers=headers_a,
        json={
            "events": [
                {
                    "period": "2024–2026",
                    "title": "Period",
                    "predicted_text": "Career & marriage",
                    "status": "correct",
                }
            ]
        },
    )
    assert all_ok_res.status_code == 200
    assert all_ok_res.json()["iteration"] == 5

    # 7. User confirms rectified chart -> saved back to birth profile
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


async def test_edit_birth_profile_resolves_place_and_recalculates_session(
    client: AsyncClient,
) -> None:
    headers = await _register_and_headers(client, "editor@example.com")

    created_res = await client.post(
        "/api/profiles",
        headers=headers,
        json={
            "name": "Wrong Name",
            "birth_date": "1996-04-10",
            "birth_time": "10:15:00",
            "place_name": "Ahmedabad",
        },
    )
    assert created_res.status_code == 201
    profile_id = created_res.json()["id"]

    sess_res = await client.post(
        "/api/kundali/sessions",
        headers=headers,
        json={"profile_id": profile_id, "uncertainty_minutes": 30},
    )
    assert sess_res.status_code == 201
    original_session = sess_res.json()
    original_lagna = original_session["chart"]["lagna"]["rashi_name"]

    # Edit profile with corrected name, date, time (12h shift changes Lagna) & new city
    edit_res = await client.patch(
        f"/api/profiles/{profile_id}",
        headers=headers,
        json={
            "name": "Riya Sharma",
            "birth_date": "1996-04-11",
            "birth_time": "22:45:00",
            "place_name": "Delhi",
            "ayanamsa": "LAHIRI",
        },
    )
    assert edit_res.status_code == 200
    edited = edit_res.json()
    assert edited["name"] == "Riya Sharma"
    assert "Delhi" in edited["place_name"]
    assert 28.0 < edited["latitude"] < 29.5

    # Existing session automatically reflects the corrected details and recalculated chart
    sessions_res = await client.get(
        f"/api/kundali/profiles/{profile_id}/sessions",
        headers=headers,
    )
    assert sessions_res.status_code == 200
    updated_session = sessions_res.json()[0]
    assert updated_session["profile_name"] == "Riya Sharma"
    assert updated_session["current_birth_date"] == "1996-04-11"
    assert updated_session["current_birth_time"] == "22:45:00"
    assert updated_session["total_shift_minutes"] == 0
    assert updated_session["chart"]["lagna"]["rashi_name"] != original_lagna
    assert "Riya Sharma" in updated_session["summary"]["headline"]

    # Match real life dated milestones directly against Dasha, Pratyantardasha & Gochar
    match_res = await client.post(
        f"/api/kundali/sessions/{updated_session['id']}/match-milestones",
        headers=headers,
        json={
            "milestones": [
                {
                    "year_or_date": "2018-06",
                    "topic": "education",
                    "note": "Completed engineering degree",
                },
                {
                    "year_or_date": "2024-05",
                    "topic": "marriage",
                    "note": "Got married in May 2024",
                },
            ]
        },
    )
    assert match_res.status_code == 200
    matched = match_res.json()
    reply = matched["messages"][-1]["content"]
    assert "2018-06" in reply
    assert "2024-05" in reply
    assert "Dasha:" in reply
    assert abs(matched["total_shift_minutes"]) <= 60
