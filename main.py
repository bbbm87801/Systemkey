#!/usr/bin/env python3
"""
MSK License System - Main Application
Provides license verification API and Discord bot management
"""

import sqlite3
import uuid
import hashlib
import json
import os
from datetime import datetime, timedelta
from flask import Flask, request, jsonify
import discord
from discord.ext import commands
import asyncio
import threading

# Initialize Flask app
app = Flask(__name__)

# Database setup
def init_database():
    """Initialize the license database"""
    conn = sqlite3.connect('licenses.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS licenses (
            license_key TEXT PRIMARY KEY,
            license_type TEXT NOT NULL,
            status TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_date TEXT NOT NULL,
            expiry_date TEXT,
            hwid TEXT,
            hwid_locked BOOLEAN DEFAULT FALSE,
            disabled_reason TEXT
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS license_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            license_key TEXT,
            action TEXT,
            timestamp TEXT,
            details TEXT
        )
    ''')
    
    conn.commit()
    conn.close()

# Initialize database on module import (after function definition)
init_database()

def generate_license_key():
    """Generate a unique MSK license key"""
    random_part = uuid.uuid4().hex[:12].upper()
    return f"MSK{random_part}"

def get_hardware_id(user_agent=None):
    """Simulate hardware ID generation (in real app, this would come from client)"""
    if user_agent:
        return hashlib.md5(user_agent.encode()).hexdigest()[:16].upper()
    return None

# Flask API Routes
@app.route('/api/verify', methods=['GET'])
def verify_license():
    """Verify a license key and bind HWID if needed"""
    license_key = request.args.get('key')
    hwid = request.args.get('hwid')
    
    if not license_key:
        return jsonify({'valid': False, 'error': 'No license key provided'}), 400
    
    if not hwid:
        return jsonify({'valid': False, 'error': 'No HWID provided'}), 400
    
    conn = sqlite3.connect('licenses.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM licenses WHERE license_key = ?', (license_key,))
    license_data = cursor.fetchone()
    
    if not license_data:
        conn.close()
        return jsonify({'valid': False, 'error': 'License key not found'})
    
    license_key_db, license_type, status, created_by, created_date, expiry_date, stored_hwid, hwid_locked, disabled_reason = license_data
    
    # Check if license is disabled
    if status == 'Disabled':
        conn.close()
        return jsonify({'valid': False, 'error': f'License disabled: {disabled_reason}'})
    
    # Check if license is expired
    if expiry_date and datetime.fromisoformat(expiry_date) < datetime.now():
        cursor.execute('UPDATE licenses SET status = ? WHERE license_key = ?', ('Expired', license_key))
        conn.commit()
        conn.close()
        return jsonify({'valid': False, 'error': 'License has expired'})
    
    # Handle HWID binding
    if not stored_hwid:
        # First use - bind HWID
        cursor.execute('UPDATE licenses SET hwid = ?, hwid_locked = TRUE WHERE license_key = ?', (hwid, license_key))
        cursor.execute('INSERT INTO license_logs (license_key, action, timestamp, details) VALUES (?, ?, ?, ?)',
                      (license_key, 'HWID_BIND', datetime.now().isoformat(), f'Auto HWID setup successful! HWID: {hwid}'))
        conn.commit()
        conn.close()
        return jsonify({'valid': True, 'message': 'License verified and HWID bound', 'type': license_type})
    
    elif stored_hwid != hwid:
        # HWID mismatch
        conn.close()
        return jsonify({'valid': False, 'error': 'License is locked to a different HWID'})
    
    # Valid license with matching HWID
    conn.close()
    return jsonify({'valid': True, 'message': 'License verified', 'type': license_type})

@app.route('/api/status', methods=['GET'])
def server_status():
    """Check if the license server is online"""
    return jsonify({'status': 'online', 'timestamp': datetime.now().isoformat()})

@app.route('/api/admin/licenses', methods=['GET'])
def get_all_licenses():
    """Get all licenses (admin only - requires API key)"""
    api_key = request.headers.get('X-API-Key')
    expected_key = os.getenv('ADMIN_API_KEY')
    
    if not expected_key or api_key != expected_key:
        return jsonify({'error': 'Unauthorized access'}), 401
    
    conn = sqlite3.connect('licenses.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT license_type, status, created_by, created_date, expiry_date, hwid_locked, disabled_reason FROM licenses ORDER BY created_date DESC')
    licenses = cursor.fetchall()
    
    license_list = []
    for license_data in licenses:
        license_type, status, created_by, created_date, expiry_date, hwid_locked, disabled_reason = license_data
        license_list.append({
            'type': license_type,
            'status': status,
            'created_by': created_by,
            'created_date': created_date,
            'expiry_date': expiry_date,
            'hwid_locked': hwid_locked,
            'disabled_reason': disabled_reason
        })
    
    conn.close()
    return jsonify({'licenses': license_list, 'count': len(license_list)})

# Discord Bot Setup
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='/', intents=intents)

@bot.event
async def on_ready():
    print(f'{bot.user} has connected to Discord!')
    try:
        synced = await bot.tree.sync()
        print(f'Synced {len(synced)} command(s)')
    except Exception as e:
        print(f'Failed to sync commands: {e}')
    print(f'Bot is ready to manage MSK licenses')

@bot.tree.command(name="createkey", description="Create a new license key")
async def create_key(interaction: discord.Interaction, license_type: str, duration: str):
    """Create a new license key"""
    valid_types = ['Dev', 'Free Trial', 'Paid', 'VIP']
    if license_type not in valid_types:
        await interaction.response.send_message(f"Invalid type. Use one of: {', '.join(valid_types)}")
        return
    
    # Generate license key
    license_key = generate_license_key()
    
    # Calculate expiry date based on duration
    expiry_date = None
    if duration.lower() != 'lifetime':
        try:
            if 'hour' in duration:
                hours = int(duration.split()[0])
                expiry_date = (datetime.now() + timedelta(hours=hours)).isoformat()
            elif 'day' in duration:
                days = int(duration.split()[0])
                expiry_date = (datetime.now() + timedelta(days=days)).isoformat()
        except:
            await interaction.response.send_message("Invalid duration format. Use: '1 hour', '30 days', or 'lifetime'")
            return
    
    # Store in database
    conn = sqlite3.connect('licenses.db')
    cursor = conn.cursor()
    
    created_date = datetime.now().isoformat()
    cursor.execute('''
        INSERT INTO licenses (license_key, license_type, status, created_by, created_date, expiry_date)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (license_key, license_type, 'Active', str(interaction.user), created_date, expiry_date))
    
    cursor.execute('INSERT INTO license_logs (license_key, action, timestamp, details) VALUES (?, ?, ?, ?)',
                  (license_key, 'CREATED', created_date, f'Created by {interaction.user}'))
    
    conn.commit()
    conn.close()
    
    # Send response
    embed = discord.Embed(title="✅ License Created Successfully!", color=0x00ff00)
    embed.add_field(name="🔑 License Key", value=license_key, inline=False)
    embed.add_field(name="📝 Type", value=license_type, inline=True)
    embed.add_field(name="⏰ Duration", value=duration, inline=True)
    embed.add_field(name="👤 Created by", value=interaction.user.mention, inline=True)
    if expiry_date:
        embed.add_field(name="📅 Expires", value=datetime.fromisoformat(expiry_date).strftime("%A, %B %d, %Y, %I:%M %p"), inline=False)
    else:
        embed.add_field(name="📅 Expires", value="Never (Lifetime)", inline=False)
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="removekey", description="Remove or disable a license key")
async def remove_key(interaction: discord.Interaction, license_key: str, reason: str = "No reason provided"):
    """Remove or disable a license key"""
    conn = sqlite3.connect('licenses.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM licenses WHERE license_key = ?', (license_key,))
    license_data = cursor.fetchone()
    
    if not license_data:
        await interaction.response.send_message(f"❌ License key {license_key} not found!")
        return
    
    # Update license status
    cursor.execute('UPDATE licenses SET status = ?, disabled_reason = ? WHERE license_key = ?', 
                  ('Disabled', reason, license_key))
    
    cursor.execute('INSERT INTO license_logs (license_key, action, timestamp, details) VALUES (?, ?, ?, ?)',
                  (license_key, 'DISABLED', datetime.now().isoformat(), f'Disabled by {interaction.user}: {reason}'))
    
    conn.commit()
    conn.close()
    
    embed = discord.Embed(title="🗑️ License Disabled", color=0xff0000)
    embed.add_field(name="🔑 License Key", value=license_key, inline=False)
    embed.add_field(name="📝 Reason", value=reason, inline=False)
    embed.add_field(name="👤 Disabled by", value=interaction.user.mention, inline=True)
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="showalldata", description="Display all created license keys with their status")
async def show_all_data(interaction: discord.Interaction):
    """Display all license keys and their status"""
    conn = sqlite3.connect('licenses.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM licenses ORDER BY created_date DESC')
    licenses = cursor.fetchall()
    
    if not licenses:
        await interaction.response.send_message("📭 No licenses found!")
        return
    
    # Build response
    response = "📊 **All Created Licenses**\n\n"
    
    active_count = 0
    expired_count = 0
    disabled_count = 0
    
    for license_data in licenses:
        license_key, license_type, status, created_by, created_date, expiry_date, hwid, hwid_locked, disabled_reason = license_data
        
        response += f"**{license_key}**\n"
        response += f"Type: {license_type} | Status: {status}\n"
        response += f"Created by: {created_by} | Date: {datetime.fromisoformat(created_date).strftime('%m/%d %H:%M')}\n"
        
        if hwid:
            response += f"HWID: {hwid} (Locked)\n"
        else:
            response += "Available for binding\n"
            
        if status == 'Disabled' and disabled_reason:
            response += f"Reason: {disabled_reason}\n"
            
        response += "─────────────────\n\n"
        
        # Count statuses
        if status == 'Active':
            active_count += 1
        elif status == 'Expired':
            expired_count += 1
        elif status == 'Disabled':
            disabled_count += 1
    
    # Add summary
    response += f"**Summary**\n"
    response += f"Active: {active_count}\n"
    response += f"Expired: {expired_count}\n"
    response += f"Disabled: {disabled_count}\n"
    response += f"Total: {len(licenses)}\n\n"
    response += f"MSK License Management • {datetime.now().strftime('%A at %I:%M %p')}"
    
    conn.close()
    
    # Split into chunks if too long for Discord
    if len(response) > 2000:
        chunks = [response[i:i+1900] for i in range(0, len(response), 1900)]
        await interaction.response.send_message(chunks[0])
        for chunk in chunks[1:]:
            await interaction.followup.send(chunk)
    else:
        await interaction.response.send_message(response)

def run_bot():
    """Run the Discord bot"""
    # Initialize database for bot process
    init_database()
    
    # Note: You'll need to set your Discord bot token
    token = os.getenv('DISCORD_BOT_TOKEN')
    if token:
        try:
            bot.run(token)
        except Exception as e:
            print(f"Bot error: {e}")
    else:
        print("Warning: DISCORD_BOT_TOKEN not set. Bot will not start.")

def run_flask():
    """Run the Flask web server"""
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)

if __name__ == '__main__':
    # Initialize database
    init_database()
    
    # Start Discord bot in a separate thread
    bot_thread = threading.Thread(target=run_bot, daemon=True)
    bot_thread.start()
    
    print("🚀 MSK License System Starting...")
    port = int(os.getenv('PORT', 5000))
    print(f"📡 License API will be available at: http://0.0.0.0:{port}")
    print("🤖 Discord bot starting...")
    print("📊 Database initialized")
    
    # Start Flask server
    run_flask()