# MSK License System

## Overview

MSK License System is a comprehensive license management solution that combines a Flask-based API backend with a Discord bot interface. The system enables creation, verification, and management of software licenses with hardware ID (HWID) binding capabilities. It provides both automated license generation through Discord commands and API endpoints for license verification, making it suitable for software distribution and user access control.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Backend Architecture
- **Flask API Server**: Lightweight REST API for license verification and management operations
- **SQLite Database**: Local file-based database for license storage with two main tables:
  - `licenses`: Core license data including keys, types, status, HWID binding
  - `license_logs`: Audit trail for all license-related actions
- **Hybrid Runtime Model**: Combines Flask web server with Discord bot in a single Python process using threading

### Authentication & Security
- **Hardware ID Binding**: Licenses can be locked to specific hardware identifiers for security
- **License Key Generation**: UUID-based key generation with custom MSK prefix format
- **Status Management**: Multi-state license system (Active, Disabled, Expired) with reason tracking

### Discord Bot Integration
- **Command-Based Interface**: Slash commands for license management operations
- **Role-Based Access**: Bot commands designed for administrative license management
- **Real-Time Status Display**: Comprehensive license overview with formatted output
- **Administrative Controls**: License creation, removal, and bulk status viewing

### Data Management
- **License Types**: Supports multiple license tiers (Dev, Free Trial, Paid, VIP)
- **Temporal Controls**: Configurable license duration from hours to lifetime
- **Audit Logging**: Complete action history with timestamps and details
- **Status Tracking**: Real-time license state management with disable reasons

## External Dependencies

### Core Framework Dependencies
- **Flask**: Web framework for API endpoints
- **discord.py**: Discord bot library with commands extension
- **SQLite3**: Built-in Python database interface

### Infrastructure Requirements
- **Domain Hosting**: msktool.shop domain for API hosting
- **Discord Application**: Bot token and application registration
- **Python Runtime**: Threading support for concurrent Flask/Discord operation

### Database Schema
- **SQLite Database**: File-based storage system
- **License Management Tables**: Normalized schema for license data and audit logs
- **HWID Binding System**: Hardware identification and locking mechanism