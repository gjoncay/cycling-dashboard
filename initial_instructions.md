Implementation Plan: "Chillycholla Cycling" Web Application

This document acts as the technical blueprint for building a local self-hosted web app in Docker to analyze personal Strava cycling data, render custom heatmaps, and journal mechanical ride details.

1. Design & Brand Specification

The design blends Sonoran Desert aesthetics with Pacific Northwest mountain and forest imagery. It uses a clean, modern high-density dashboard interface.

Primary Accent Colors:

Pine Green: #58855f (Used for left navigation sidebar, core button styles, and road cycling stats highlight)

Desert Tan: #e0882f (Used as the core active accent color, brand text highlight, and mountain biking stats highlight)

Surface & Background Colors:

Site Background: Soft, clean sand-beige background (#f5efe6)

Sidebar Navigation: Solid Pine Green background (#58855f) with light slate/white text and iconography.

Cards/Containers: Dark charcoal panels (#2c2e2c) with clean borders to give the metrics a premium, high-contrast appearance.

Map Background: Neutral dark gray canvas to make decoded route polyline paths stand out cleanly (no green background on map).

2. Core Functional Requirements

A. Left Navigation Panel (Pine Green #58855f Background)

App Brand Logo/Header: "Chillycholla Cycling" with a simple desert/cactus/mountain icon.

Nav Items: Dashboard, Heatmap, Journal, Settings 

B. Stats Dashboard

Primary Metrics: Cards detailing Total Mileage, Total Vertical Ascent, and Training Hours (segmented by Week, Month, and Year).

Ride Filter: Toggle buttons to filter statistics between Road Cycling (sport_type: "Ride") and Mountain Biking (sport_type: "MountainBikeRide").

Trend Graphs: Time-series charts visualizing monthly cumulative mileage and monthly elevation gain, styled using the brand green and tan colors.

C. Map-Based Heatmap (Gray Canvas Background)

Map Base: High-contrast dark gray map base layer.

Render Layer: Decodes Strava's coordinate polylines on the client side and draws them as overlay paths.

Color coding: Paved road rides render in glowing primary brand blue or orange; off-road trail rides render in glowing brand green.

Interaction: Clicking a route path displays a small popup containing ride statistics and a link to the linked journal entry.

D. Notes & Journal

Ride Log Table: A list of recently synced activities. Clicking a row loads that specific ride.

Dual-Pane Editor: A write pane (markdown supported) on the left, and a rendered preview on the right.

Fields:

Qualitative Notes: Ride feel, route notes, weather.

Mechanical log: Tire pressure (PSI front/rear), suspension settings (fork/rear shock air pressure or clicker adjustments).

Database Mapping: Journal entries must link 1:1 using the Strava Activity ID as a foreign key with cascade rules.

3. Database Schema (SQLite or PostgreSQL)

The schema must keep synced Strava activities separate from custom notes while maintaining relational integrity.

CREATE TABLE activities (
    activity_id BIGINT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    distance FLOAT NOT NULL,
    moving_time INTEGER NOT NULL,
    elapsed_time INTEGER NOT NULL,
    total_elevation_gain FLOAT NOT NULL,
    sport_type VARCHAR(50) NOT NULL,
    start_date TIMESTAMP NOT NULL,
    summary_polyline TEXT,
    gear_id VARCHAR(50)
);

CREATE TABLE journal_notes (
    note_id INTEGER PRIMARY KEY AUTOINCREMENT,
    activity_id BIGINT UNIQUE NOT NULL,
    ride_conditions_weather TEXT,
    notes_markdown TEXT,
    tire_pressure_front FLOAT,
    tire_pressure_rear FLOAT,
    suspension_settings TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (activity_id) REFERENCES activities(activity_id) ON DELETE CASCADE
);

CREATE TABLE strava_auth (
    id INTEGER PRIMARY KEY,
    access_token TEXT NOT NULL,
    refresh_token TEXT NOT NULL,
    expires_at INTEGER NOT NULL
);

