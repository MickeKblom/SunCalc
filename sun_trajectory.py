"""
Sun Trajectory Calculator
Plots the sun's elevation angle throughout the day for a given location and date.
Supports city search with automatic timezone/DST handling.

Run: python sun_trajectory.py
"""

import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import json
import os


def load_cities():
    """Load cities database from JSON file."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    cities_path = os.path.join(script_dir, "cities.json")
    with open(cities_path, "r", encoding="utf-8") as f:
        return json.load(f)


def solar_declination(day_of_year: int) -> float:
    """
    Calculate the solar declination angle in degrees.
    
    The declination is the angle between the sun and the celestial equator.
    It varies from -23.45° (winter solstice) to +23.45° (summer solstice).
    """
    return -23.45 * np.cos(np.radians(360 / 365 * (day_of_year + 10)))


def sun_elevation(latitude: float, declination: float, hour: float) -> float:
    """
    Calculate the sun's elevation angle above the horizon.
    
    Args:
        latitude: Observer's latitude in degrees (-90 to 90)
        declination: Solar declination in degrees
        hour: Solar time in hours (0-24, where 12 is solar noon)
    
    Returns:
        Sun elevation angle in degrees (negative means below horizon)
    """
    lat_rad = np.radians(latitude)
    dec_rad = np.radians(declination)
    hour_angle = np.radians(15 * (hour - 12))
    
    sin_elevation = (
        np.sin(lat_rad) * np.sin(dec_rad) +
        np.cos(lat_rad) * np.cos(dec_rad) * np.cos(hour_angle)
    )
    sin_elevation = np.clip(sin_elevation, -1, 1)
    
    return np.degrees(np.arcsin(sin_elevation))


def calculate_solar_noon_offset(longitude: float, timezone: str, date: datetime) -> float:
    """
    Calculate how many hours after midnight (local time) solar noon occurs.
    
    Solar noon is when the sun crosses the local meridian.
    This depends on longitude and the timezone offset (including DST).
    
    Args:
        longitude: Longitude in degrees (positive = East)
        timezone: IANA timezone string (e.g., "Europe/Amsterdam")
        date: Date for the calculation (needed for DST)
    
    Returns:
        Hour of solar noon in local time
    """
    # Get the UTC offset for this timezone on this date
    tz = ZoneInfo(timezone)
    local_noon = datetime(date.year, date.month, date.day, 12, 0, 0, tzinfo=tz)
    utc_offset_hours = local_noon.utcoffset().total_seconds() / 3600
    
    # Solar noon in UTC occurs at 12:00 - (longitude / 15) hours
    # Because Earth rotates 15° per hour, and positive longitude is East
    solar_noon_utc = 12.0 - (longitude / 15.0)
    
    # Convert to local time
    solar_noon_local = solar_noon_utc + utc_offset_hours
    
    # Normalize to 0-24 range
    while solar_noon_local < 0:
        solar_noon_local += 24
    while solar_noon_local >= 24:
        solar_noon_local -= 24
    
    return solar_noon_local


def plot_sun_trajectory(latitude: float, longitude: float, timezone: str, 
                        date: datetime, city_name: str, fig, ax) -> None:
    """
    Plot the sun's elevation angle throughout the day in local time.
    """
    ax.clear()
    
    # Check if selected date is today (in the target timezone)
    tz = ZoneInfo(timezone)
    now_in_tz = datetime.now(tz)
    is_today = (date.year == now_in_tz.year and 
                date.month == now_in_tz.month and 
                date.day == now_in_tz.day)
    
    day_of_year = date.timetuple().tm_yday
    declination = solar_declination(day_of_year)
    
    # Calculate when solar noon occurs in local time
    solar_noon_local = calculate_solar_noon_offset(longitude, timezone, date)
    
    # Generate local time points (every minute)
    local_hours = np.linspace(0, 24, 1441)
    
    # Convert local time to solar time
    # Solar time = local time - (solar_noon_local - 12)
    solar_hours = local_hours - (solar_noon_local - 12)
    
    # Calculate elevation for each time point
    elevations = sun_elevation(latitude, declination, solar_hours)
    
    # Find max elevation and when it occurs
    max_elevation = np.max(elevations)
    noon_idx = np.argmax(elevations)
    actual_solar_noon = local_hours[noon_idx]
    
    # Find sunrise and sunset
    above_horizon = elevations > 0
    if np.any(above_horizon) and np.any(~above_horizon):
        transitions = np.diff(above_horizon.astype(int))
        sunrise_indices = np.where(transitions == 1)[0]
        sunset_indices = np.where(transitions == -1)[0]
        
        if len(sunrise_indices) > 0:
            sunrise_hour = local_hours[sunrise_indices[0] + 1]
        else:
            sunrise_hour = None
            
        if len(sunset_indices) > 0:
            sunset_hour = local_hours[sunset_indices[0]]
        else:
            sunset_hour = None
            
        if sunrise_hour is not None and sunset_hour is not None:
            if sunset_hour > sunrise_hour:
                daylight_hours = sunset_hour - sunrise_hour
            else:
                daylight_hours = (24 - sunrise_hour) + sunset_hour
        else:
            daylight_hours = None
    elif np.all(above_horizon):
        sunrise_hour = sunset_hour = None
        daylight_hours = 24.0
    else:
        sunrise_hour = sunset_hour = daylight_hours = 0.0
    
    # Plot
    ax.plot(local_hours, elevations, 'orange', linewidth=2.5, label='Sun Elevation')
    ax.fill_between(local_hours, 0, elevations, where=(elevations > 0), 
                    alpha=0.3, color='yellow', label='Daylight')
    ax.fill_between(local_hours, 0, elevations, where=(elevations <= 0), 
                    alpha=0.2, color='darkblue', label='Night')
    ax.axhline(y=0, color='gray', linestyle='--', linewidth=1, label='Horizon')
    
    # Mark solar noon
    ax.scatter([actual_solar_noon], [max_elevation], color='red', s=100, zorder=5)
    ax.annotate(f'Solar Noon\n{max_elevation:.1f}°', 
                xy=(actual_solar_noon, max_elevation), 
                xytext=(actual_solar_noon + 0.8, max_elevation - 5),
                fontsize=9, ha='left')
    
    # Mark current time with sun symbol if viewing today
    current_hour = None
    current_elevation = None
    if is_today:
        current_hour = now_in_tz.hour + now_in_tz.minute / 60.0
        # Find the elevation at current time
        current_solar_hour = current_hour - (solar_noon_local - 12)
        current_elevation = sun_elevation(latitude, declination, current_solar_hour)
        
        # Draw sun marker (yellow circle with rays)
        ax.scatter([current_hour], [current_elevation], 
                   color='gold', s=200, zorder=10, edgecolors='orange', linewidths=2,
                   marker='o', label='Now')
        # Add sun rays effect
        ax.scatter([current_hour], [current_elevation], 
                   color='yellow', s=400, zorder=9, alpha=0.3, marker='o')
        
        # Annotate with current time
        time_str = now_in_tz.strftime('%H:%M')
        ax.annotate(f'Now: {time_str}\n{current_elevation:.1f}°', 
                    xy=(current_hour, current_elevation),
                    xytext=(current_hour + 0.5, current_elevation + 8),
                    fontsize=9, ha='left', fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='gold', alpha=0.7))
    tz_abbr = datetime(date.year, date.month, date.day, 12, tzinfo=tz).strftime('%Z')
    
    # Configure axes
    ax.set_xlim(0, 24)
    ax.set_xticks(range(0, 25, 2))
    ax.set_xticklabels([f'{h:02d}:00' for h in range(0, 25, 2)])
    ax.set_xlabel(f'Local Time ({tz_abbr})', fontsize=11)
    ax.set_ylabel('Sun Elevation (degrees)', fontsize=11)
    
    # Title
    hemisphere = "N" if latitude >= 0 else "S"
    lon_dir = "E" if longitude >= 0 else "W"
    title = f'{city_name} ({abs(latitude):.2f}°{hemisphere}, {abs(longitude):.2f}°{lon_dir})\n{date.strftime("%B %d, %Y")}'
    ax.set_title(title, fontsize=12, fontweight='bold')
    
    # Info text
    info_lines = [
        f'Timezone: {timezone}',
        f'Solar Declination: {declination:.2f}°',
        f'Max Elevation: {max_elevation:.2f}°',
    ]
    
    if sunrise_hour is not None:
        info_lines.append(f'Sunrise: {int(sunrise_hour):02d}:{int((sunrise_hour % 1) * 60):02d}')
    if sunset_hour is not None:
        info_lines.append(f'Sunset: {int(sunset_hour):02d}:{int((sunset_hour % 1) * 60):02d}')
    if daylight_hours is not None and daylight_hours > 0:
        info_lines.append(f'Daylight: {daylight_hours:.1f} hours')
    elif daylight_hours == 24.0:
        info_lines.append('Midnight Sun')
    elif daylight_hours == 0.0:
        info_lines.append('Polar Night')
    
    info_lines.append(f'Solar Noon: {int(actual_solar_noon):02d}:{int((actual_solar_noon % 1) * 60):02d}')
    
    if is_today and current_elevation is not None:
        status = "above" if current_elevation > 0 else "below"
        info_lines.append(f'Current: {current_elevation:.1f}° ({status} horizon)')
    
    ax.text(0.02, 0.98, '\n'.join(info_lines), transform=ax.transAxes, fontsize=9,
            verticalalignment='top', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
    
    ax.legend(loc='upper right', fontsize=9)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()


class SunCalculatorApp:
    """Tkinter GUI application for the sun trajectory calculator."""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Sun Trajectory Calculator")
        self.root.geometry("1100x750")
        
        # Load cities
        self.cities = load_cities()
        self.filtered_cities = self.cities.copy()
        
        # Main frame
        main_frame = ttk.Frame(root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Top section with inputs
        top_frame = ttk.Frame(main_frame)
        top_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Left: Manual inputs
        left_frame = ttk.LabelFrame(top_frame, text="Manual Input", padding="5")
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        
        # Latitude
        lat_frame = ttk.Frame(left_frame)
        lat_frame.pack(fill=tk.X, pady=2)
        ttk.Label(lat_frame, text="Latitude:", width=10).pack(side=tk.LEFT)
        self.latitude_var = tk.StringVar(value="52.37")
        self.latitude_entry = ttk.Entry(lat_frame, textvariable=self.latitude_var, width=10)
        self.latitude_entry.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(lat_frame, text="°", width=2).pack(side=tk.LEFT)
        
        # Longitude
        lon_frame = ttk.Frame(left_frame)
        lon_frame.pack(fill=tk.X, pady=2)
        ttk.Label(lon_frame, text="Longitude:", width=10).pack(side=tk.LEFT)
        self.longitude_var = tk.StringVar(value="4.90")
        self.longitude_entry = ttk.Entry(lon_frame, textvariable=self.longitude_var, width=10)
        self.longitude_entry.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(lon_frame, text="°", width=2).pack(side=tk.LEFT)
        
        # Timezone
        tz_frame = ttk.Frame(left_frame)
        tz_frame.pack(fill=tk.X, pady=2)
        ttk.Label(tz_frame, text="Timezone:", width=10).pack(side=tk.LEFT)
        self.timezone_var = tk.StringVar(value="Europe/Amsterdam")
        self.timezone_entry = ttk.Entry(tz_frame, textvariable=self.timezone_var, width=20)
        self.timezone_entry.pack(side=tk.LEFT)
        
        # Date
        date_frame = ttk.Frame(left_frame)
        date_frame.pack(fill=tk.X, pady=2)
        ttk.Label(date_frame, text="Date:", width=10).pack(side=tk.LEFT)
        self.date_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.date_entry = ttk.Entry(date_frame, textvariable=self.date_var, width=12)
        self.date_entry.pack(side=tk.LEFT)
        
        # Plot button
        self.plot_button = ttk.Button(left_frame, text="Plot Trajectory", command=self.update_plot)
        self.plot_button.pack(pady=(10, 0))
        
        # Right: City search
        right_frame = ttk.LabelFrame(top_frame, text="City Search", padding="5")
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Search bar
        search_frame = ttk.Frame(right_frame)
        search_frame.pack(fill=tk.X, pady=(0, 5))
        ttk.Label(search_frame, text="Search:").pack(side=tk.LEFT, padx=(0, 5))
        self.search_var = tk.StringVar()
        self.search_var.trace('w', self.filter_cities)
        self.search_entry = ttk.Entry(search_frame, textvariable=self.search_var, width=30)
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # City listbox with scrollbar
        list_frame = ttk.Frame(right_frame)
        list_frame.pack(fill=tk.BOTH, expand=True)
        
        self.city_listbox = tk.Listbox(list_frame, height=6, font=('Consolas', 10))
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.city_listbox.yview)
        self.city_listbox.configure(yscrollcommand=scrollbar.set)
        
        self.city_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.city_listbox.bind('<<ListboxSelect>>', self.on_city_select)
        self.city_listbox.bind('<Double-1>', self.on_city_double_click)
        
        # Populate city list
        self.populate_city_list()
        
        # Create matplotlib figure
        self.fig, self.ax = plt.subplots(figsize=(10, 5))
        self.canvas = FigureCanvasTkAgg(self.fig, master=main_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
        # Bind Enter key
        self.latitude_entry.bind('<Return>', lambda e: self.update_plot())
        self.longitude_entry.bind('<Return>', lambda e: self.update_plot())
        self.date_entry.bind('<Return>', lambda e: self.update_plot())
        
        # Initial plot
        self.update_plot()
    
    def populate_city_list(self):
        """Populate the city listbox with filtered cities."""
        self.city_listbox.delete(0, tk.END)
        for city in self.filtered_cities:
            state = city.get('state', '')
            if state:
                display = f"{city['city']}, {state}, {city['country']}"
            else:
                display = f"{city['city']}, {city['country']}"
            self.city_listbox.insert(tk.END, display)
    
    def filter_cities(self, *args):
        """Filter cities based on search text."""
        search_text = self.search_var.get().lower()
        if search_text:
            self.filtered_cities = [
                c for c in self.cities 
                if (search_text in c['city'].lower() or 
                    search_text in c['country'].lower() or
                    search_text in c.get('state', '').lower())
            ]
        else:
            self.filtered_cities = self.cities.copy()
        self.populate_city_list()
    
    def on_city_select(self, event):
        """Handle city selection (single click)."""
        selection = self.city_listbox.curselection()
        if selection:
            idx = selection[0]
            city = self.filtered_cities[idx]
            self.latitude_var.set(f"{city['lat']:.4f}")
            self.longitude_var.set(f"{city['lon']:.4f}")
            self.timezone_var.set(city['tz'])
    
    def on_city_double_click(self, event):
        """Handle city double-click (select and plot)."""
        self.on_city_select(event)
        self.update_plot()
    
    def update_plot(self):
        """Update the plot with current input values."""
        try:
            latitude = float(self.latitude_var.get())
            if not -90 <= latitude <= 90:
                messagebox.showerror("Error", "Latitude must be between -90 and 90 degrees.")
                return
            
            longitude = float(self.longitude_var.get())
            if not -180 <= longitude <= 180:
                messagebox.showerror("Error", "Longitude must be between -180 and 180 degrees.")
                return
            
            timezone = self.timezone_var.get().strip()
            try:
                ZoneInfo(timezone)
            except Exception:
                messagebox.showerror("Error", f"Invalid timezone: {timezone}")
                return
            
            date_str = self.date_var.get().strip()
            try:
                date = datetime.strptime(date_str, "%Y-%m-%d")
            except ValueError:
                messagebox.showerror("Error", "Date must be in YYYY-MM-DD format.")
                return
            
            # Determine city name for display
            city_name = "Custom Location"
            for city in self.cities:
                if (abs(city['lat'] - latitude) < 0.01 and 
                    abs(city['lon'] - longitude) < 0.01):
                    state = city.get('state', '')
                    if state:
                        city_name = f"{city['city']}, {state}, {city['country']}"
                    else:
                        city_name = f"{city['city']}, {city['country']}"
                    break
            
            plot_sun_trajectory(latitude, longitude, timezone, date, city_name, self.fig, self.ax)
            self.canvas.draw()
            
        except ValueError as e:
            messagebox.showerror("Error", f"Invalid input: {e}")


def main():
    """Main function to run the sun trajectory calculator."""
    root = tk.Tk()
    app = SunCalculatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
