"""
Sun Trajectory Calculator
Plots the sun's elevation angle throughout the day for multiple locations.
Supports city search with automatic timezone/DST handling.

Run: python sun_trajectory.py
"""

import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from datetime import datetime
from zoneinfo import ZoneInfo
import json
import os

# Colors for multiple cities
CITY_COLORS = [
    '#FF6B00',  # Orange
    '#2196F3',  # Blue
    '#4CAF50',  # Green
    '#E91E63',  # Pink
    '#9C27B0',  # Purple
]


def load_cities():
    """Load cities database from JSON file."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    cities_path = os.path.join(script_dir, "cities.json")
    with open(cities_path, "r", encoding="utf-8") as f:
        return json.load(f)


def solar_declination(day_of_year: int) -> float:
    """Calculate the solar declination angle in degrees."""
    return -23.45 * np.cos(np.radians(360 / 365 * (day_of_year + 10)))


def sun_elevation(latitude: float, declination: float, hour: float) -> float:
    """Calculate the sun's elevation angle above the horizon."""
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
    """Calculate hour of solar noon in local time."""
    tz = ZoneInfo(timezone)
    local_noon = datetime(date.year, date.month, date.day, 12, 0, 0, tzinfo=tz)
    utc_offset_hours = local_noon.utcoffset().total_seconds() / 3600
    solar_noon_utc = 12.0 - (longitude / 15.0)
    solar_noon_local = solar_noon_utc + utc_offset_hours
    
    while solar_noon_local < 0:
        solar_noon_local += 24
    while solar_noon_local >= 24:
        solar_noon_local -= 24
    return solar_noon_local


def plot_multi_city(city_slots, date: datetime, fig, ax, day_only: bool = False) -> None:
    """
    Plot sun trajectories for multiple cities.
    Each city's curve is shifted based on its timezone offset relative to the first city.
    
    Args:
        city_slots: List of city data dicts with 'enabled', 'lat', 'lon', 'tz', 'name'
        date: Date for calculation
        day_only: If True, only show sun above horizon
    """
    ax.clear()
    
    # Get enabled cities
    enabled_cities = [c for c in city_slots if c.get('enabled') and c.get('name')]
    
    if not enabled_cities:
        ax.text(0.5, 0.5, 'No cities selected.\nDouble-click a city to add it.', 
                transform=ax.transAxes, ha='center', va='center', fontsize=14)
        ax.set_xlim(0, 24)
        ax.set_ylim(-90, 90) if not day_only else ax.set_ylim(0, 90)
        fig.tight_layout()
        return
    
    day_of_year = date.timetuple().tm_yday
    declination = solar_declination(day_of_year)
    
    # Use first city as reference for time axis
    ref_city = enabled_cities[0]
    ref_tz = ZoneInfo(ref_city['tz'])
    ref_dt = datetime(date.year, date.month, date.day, 12, 0, 0, tzinfo=ref_tz)
    ref_utc_offset = ref_dt.utcoffset().total_seconds() / 3600
    
    now_in_ref = datetime.now(ref_tz)
    is_today = (date.year == now_in_ref.year and 
                date.month == now_in_ref.month and 
                date.day == now_in_ref.day)
    
    current_hour_ref = now_in_ref.hour + now_in_ref.minute / 60.0 + now_in_ref.second / 3600.0
    
    # Determine view window (in reference city's local time) - exactly 24 hours
    if is_today:
        # Center slightly left of current time (6h behind, 18h ahead)
        view_start = current_hour_ref - 6
        view_end = view_start + 24  # Exactly 24 hours wide
    else:
        view_start = 0
        view_end = 24
    
    # Plot horizon line
    ax.axhline(y=0, color='#444444', linestyle='-', linewidth=2, label='Horizon', zorder=1)
    
    # Plot each city
    info_lines = [f'Date: {date.strftime("%B %d, %Y")}', f'Declination: {declination:.1f}°', '']
    
    for i, city_data in enumerate(enabled_cities):
        color = CITY_COLORS[i % len(CITY_COLORS)]
        lat = city_data['lat']
        lon = city_data['lon']
        tz_str = city_data['tz']
        name = city_data['name']
        
        # Get this city's timezone offset
        city_tz = ZoneInfo(tz_str)
        city_dt = datetime(date.year, date.month, date.day, 12, 0, 0, tzinfo=city_tz)
        city_utc_offset = city_dt.utcoffset().total_seconds() / 3600
        
        # Time offset from reference city (positive = ahead of reference)
        tz_offset = city_utc_offset - ref_utc_offset
        
        # Generate time points in THIS CITY's local time (extended range for full coverage)
        city_local_hours = np.linspace(-24, 48, 4321)
        
        # Convert to reference city's time for plotting
        # If city is 6 hours ahead, when it's 12:00 there, it's 06:00 at reference
        ref_hours_for_plot = city_local_hours - tz_offset
        
        # Calculate solar noon in city's local time
        solar_noon_local = calculate_solar_noon_offset(lon, tz_str, date)
        
        # Calculate elevation based on city's solar time
        solar_hours = city_local_hours - (solar_noon_local - 12)
        elevations = sun_elevation(lat, declination, solar_hours)
        
        # Mask for day only mode
        if day_only:
            elevations_plot = np.where(elevations > 0, elevations, np.nan)
        else:
            elevations_plot = elevations
        
        # Plot trajectory (x-axis is reference city's local time)
        ax.plot(ref_hours_for_plot, elevations_plot, color=color, linewidth=2.5, 
                label=f'{name}', zorder=3+i)
        
        # Fill daylight area (yellow)
        ax.fill_between(ref_hours_for_plot, 0, elevations, where=(elevations > 0), 
                        alpha=0.25, color='yellow', zorder=2)
        
        # Fill night area (dark blue) - only in night+day mode
        if not day_only:
            ax.fill_between(ref_hours_for_plot, 0, elevations, where=(elevations <= 0), 
                            alpha=0.2, color='darkblue', zorder=2)
        
        # Find max elevation and solar noon in city's local time
        mask_day = (city_local_hours >= 0) & (city_local_hours <= 24)
        day_elevations = elevations[mask_day]
        day_hours_city = city_local_hours[mask_day]
        max_elev = np.max(day_elevations)
        noon_idx = np.argmax(day_elevations)
        solar_noon_city = day_hours_city[noon_idx]
        
        # Find sunrise/sunset in city's local time
        above = day_elevations > 0
        if np.any(above) and np.any(~above):
            trans = np.diff(above.astype(int))
            sr_idx = np.where(trans == 1)[0]
            ss_idx = np.where(trans == -1)[0]
            sunrise_city = day_hours_city[sr_idx[0] + 1] if len(sr_idx) > 0 else None
            sunset_city = day_hours_city[ss_idx[0]] if len(ss_idx) > 0 else None
        else:
            sunrise_city = sunset_city = None
        
        # Get timezone abbreviation
        tz_abbr = city_dt.strftime('%Z')
        
        # Add to info (showing city's local times)
        info_lines.append(f'● {name} ({tz_abbr})')
        info_lines.append(f'   Max: {max_elev:.1f}° at {int(solar_noon_city):02d}:{int((solar_noon_city%1)*60):02d}')
        if sunrise_city and sunset_city:
            info_lines.append(f'   ↑{int(sunrise_city):02d}:{int((sunrise_city%1)*60):02d}  ↓{int(sunset_city):02d}:{int((sunset_city%1)*60):02d}')
        info_lines.append('')
        
        # Current sun marker
        if is_today:
            now_city = datetime.now(city_tz)
            city_hour = now_city.hour + now_city.minute / 60.0
            city_solar = city_hour - (solar_noon_local - 12)
            city_elev = sun_elevation(lat, declination, city_solar)
            
            # Position on plot is in reference time
            marker_ref_hour = city_hour - tz_offset
            
            if not day_only or city_elev > 0:
                ax.scatter([marker_ref_hour], [city_elev], color=color, s=200, zorder=10+i,
                           edgecolors='white', linewidths=2, marker='o')
    
    # Draw NOW line if today (at reference city's current time)
    if is_today:
        ax.axvline(x=current_hour_ref, color='gold', linestyle='-', linewidth=3, alpha=0.8, zorder=5)
        time_str = now_in_ref.strftime('%H:%M:%S')
        ref_tz_abbr = ref_dt.strftime('%Z')
        y_pos = 85 if not day_only else 85
        ax.annotate(f'NOW  {time_str} ({ref_tz_abbr})', xy=(current_hour_ref, y_pos),
                    fontsize=12, ha='center', va='top', fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.5', facecolor='gold', alpha=0.9, 
                              edgecolor='darkorange', linewidth=2), zorder=20)
    
    # Configure axes - FIXED SCALE
    ax.set_xlim(view_start, view_end)
    if day_only:
        ax.set_ylim(0, 90)
    else:
        ax.set_ylim(-90, 90)
    
    # X-axis ticks (reference city's local time)
    ref_tz_abbr = ref_dt.strftime('%Z')
    if is_today:
        # Ticks every 2 hours, staying within view window
        tick_start = int(np.ceil(view_start / 2)) * 2
        tick_end = int(np.floor(view_end / 2)) * 2
        ticks = list(range(tick_start, tick_end + 1, 2))
        ax.set_xticks(ticks)
        ax.set_xticklabels([f'{int(h) % 24:02d}:00' for h in ticks], fontsize=11)
        ax.set_xlabel(f'Local Time ({ref_tz_abbr}) - Live View', fontsize=13, fontweight='bold')
    else:
        ax.set_xticks(range(0, 25, 2))
        ax.set_xticklabels([f'{h:02d}:00' for h in range(0, 25, 2)], fontsize=11)
        ax.set_xlabel(f'Local Time ({ref_tz_abbr})', fontsize=13)
    
    ax.set_ylabel('Sun Elevation (degrees)', fontsize=13)
    ax.tick_params(axis='y', labelsize=11)
    
    # Title
    title = f'Sun Trajectories - {date.strftime("%B %d, %Y")}'
    if is_today:
        title += ' - LIVE'
    ax.set_title(title, fontsize=14, fontweight='bold')
    
    # Info text
    ax.text(0.02, 0.98, '\n'.join(info_lines), transform=ax.transAxes, fontsize=10,
            verticalalignment='top', family='monospace',
            bbox=dict(boxstyle='round', facecolor='white', alpha=0.85))
    
    ax.legend(loc='upper right', fontsize=10)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()


class CitySlot:
    """Widget for a single city slot."""
    
    def __init__(self, parent, slot_num, color, on_change, on_remove):
        self.slot_num = slot_num
        self.color = color
        self.on_change = on_change
        self.on_remove = on_remove
        self.data = {'enabled': False, 'lat': None, 'lon': None, 'tz': None, 'name': None}
        
        # Frame with colored left border
        self.frame = ttk.Frame(parent)
        self.frame.pack(fill=tk.X, pady=2)
        
        # Color indicator
        self.color_label = tk.Label(self.frame, text='●', fg=color, font=('Arial', 14))
        self.color_label.pack(side=tk.LEFT, padx=(0, 5))
        
        # Checkbox
        self.enabled_var = tk.BooleanVar(value=False)
        self.checkbox = ttk.Checkbutton(self.frame, text=f'City {slot_num}', 
                                         variable=self.enabled_var, command=self._on_toggle)
        self.checkbox.pack(side=tk.LEFT)
        
        # City name label
        self.name_label = ttk.Label(self.frame, text='(empty)', foreground='gray', font=('Arial', 10))
        self.name_label.pack(side=tk.LEFT, padx=(10, 0))
        
        # Remove button
        self.remove_btn = ttk.Button(self.frame, text='✕', width=3, command=self._on_remove)
        self.remove_btn.pack(side=tk.RIGHT, padx=(5, 0))
        self.remove_btn.state(['disabled'])
    
    def _on_toggle(self):
        self.data['enabled'] = self.enabled_var.get()
        self.on_change()
    
    def _on_remove(self):
        self.clear()
        self.on_remove(self.slot_num)
    
    def set_city(self, lat, lon, tz, name):
        """Assign a city to this slot."""
        self.data = {'enabled': True, 'lat': lat, 'lon': lon, 'tz': tz, 'name': name}
        self.enabled_var.set(True)
        # Truncate name if too long
        display_name = name if len(name) <= 30 else name[:27] + '...'
        self.name_label.config(text=display_name, foreground='black')
        self.remove_btn.state(['!disabled'])
        self.on_change()
    
    def clear(self):
        """Clear this slot."""
        self.data = {'enabled': False, 'lat': None, 'lon': None, 'tz': None, 'name': None}
        self.enabled_var.set(False)
        self.name_label.config(text='(empty)', foreground='gray')
        self.remove_btn.state(['disabled'])
        self.on_change()
    
    def get_data(self):
        return self.data.copy()


class SunCalculatorApp:
    """Tkinter GUI application for the sun trajectory calculator."""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Sun Trajectory Calculator")
        self.root.geometry("1300x850")
        
        # Configure styles
        style = ttk.Style()
        style.configure('TLabel', font=('Arial', 11))
        style.configure('TButton', font=('Arial', 11, 'bold'))
        style.configure('TCheckbutton', font=('Arial', 11))
        style.configure('TLabelframe.Label', font=('Arial', 11, 'bold'))
        
        # Load cities
        self.cities = load_cities()
        self.filtered_cities = self.cities.copy()
        
        # Main frame
        main_frame = ttk.Frame(root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Top section
        top_frame = ttk.Frame(main_frame)
        top_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Left: City slots
        left_frame = ttk.LabelFrame(top_frame, text="Cities to Compare", padding="8")
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        
        # City slots
        self.city_slots = []
        for i in range(5):
            slot = CitySlot(left_frame, i+1, CITY_COLORS[i], self.update_plot, self.on_slot_remove)
            self.city_slots.append(slot)
        
        # Date frame
        date_frame = ttk.Frame(left_frame)
        date_frame.pack(fill=tk.X, pady=(10, 3))
        ttk.Label(date_frame, text="Date:", width=8).pack(side=tk.LEFT)
        self.date_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.date_entry = ttk.Entry(date_frame, textvariable=self.date_var, width=14, font=('Arial', 11))
        self.date_entry.pack(side=tk.LEFT)
        self.date_entry.bind('<Return>', lambda e: self.update_plot())
        
        # Day Only checkbox
        options_frame = ttk.Frame(left_frame)
        options_frame.pack(fill=tk.X, pady=(8, 3))
        self.day_only_var = tk.BooleanVar(value=False)
        self.day_only_check = ttk.Checkbutton(options_frame, text="Day Only (0-90°)", 
                                               variable=self.day_only_var, command=self.update_plot)
        self.day_only_check.pack(side=tk.LEFT)
        
        # Middle: City search
        middle_frame = ttk.LabelFrame(top_frame, text="City Search (67,000+ cities)", padding="8")
        middle_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Search bar
        search_frame = ttk.Frame(middle_frame)
        search_frame.pack(fill=tk.X, pady=(0, 5))
        ttk.Label(search_frame, text="🔍 Search:").pack(side=tk.LEFT, padx=(0, 5))
        self.search_var = tk.StringVar()
        self.search_var.trace('w', self.filter_cities)
        self.search_entry = ttk.Entry(search_frame, textvariable=self.search_var, width=30, font=('Arial', 11))
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # City listbox
        list_frame = ttk.Frame(middle_frame)
        list_frame.pack(fill=tk.BOTH, expand=True)
        
        self.city_listbox = tk.Listbox(list_frame, height=8, font=('Consolas', 11))
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.city_listbox.yview)
        self.city_listbox.configure(yscrollcommand=scrollbar.set)
        self.city_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.city_listbox.bind('<Double-1>', self.on_city_double_click)
        
        # Add button
        add_frame = ttk.Frame(middle_frame)
        add_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(add_frame, text="Double-click city to add to next empty slot", 
                  font=('Arial', 10, 'italic'), foreground='gray').pack(side=tk.LEFT)
        
        self.populate_city_list()
        
        # Create matplotlib figure
        self.fig, self.ax = plt.subplots(figsize=(11, 5))
        self.canvas = FigureCanvasTkAgg(self.fig, master=main_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
        # Initial plot
        self.update_plot()
        
        # Auto-refresh
        self.auto_refresh()
    
    def populate_city_list(self):
        """Populate the city listbox."""
        self.city_listbox.delete(0, tk.END)
        for city in self.filtered_cities[:500]:  # Limit for performance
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
    
    def on_city_double_click(self, event):
        """Add city to next empty slot."""
        selection = self.city_listbox.curselection()
        if not selection:
            return
        
        idx = selection[0]
        city = self.filtered_cities[idx]
        
        # Build display name
        state = city.get('state', '')
        if state:
            name = f"{city['city']}, {state}, {city['country']}"
        else:
            name = f"{city['city']}, {city['country']}"
        
        # Find first empty slot
        for slot in self.city_slots:
            if not slot.data.get('name'):
                slot.set_city(city['lat'], city['lon'], city['tz'], name)
                return
        
        # All slots full - replace last one
        self.city_slots[-1].set_city(city['lat'], city['lon'], city['tz'], name)
    
    def on_slot_remove(self, slot_num):
        """Handle slot removal."""
        self.update_plot()
    
    def auto_refresh(self):
        """Auto-refresh for live view."""
        try:
            date_str = self.date_var.get().strip()
            date = datetime.strptime(date_str, "%Y-%m-%d")
            
            # Check if any city is enabled and if today
            enabled = [s for s in self.city_slots if s.data.get('enabled') and s.data.get('tz')]
            if enabled:
                tz = ZoneInfo(enabled[0].data['tz'])
                now = datetime.now(tz)
                is_today = (date.year == now.year and date.month == now.month and date.day == now.day)
                if is_today:
                    self.update_plot()
        except Exception:
            pass
        
        self.root.after(1000, self.auto_refresh)
    
    def update_plot(self):
        """Update the plot with all enabled cities."""
        try:
            date_str = self.date_var.get().strip()
            date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            return
        
        city_data = [slot.get_data() for slot in self.city_slots]
        day_only = self.day_only_var.get()
        
        plot_multi_city(city_data, date, self.fig, self.ax, day_only)
        self.canvas.draw()


def main():
    root = tk.Tk()
    app = SunCalculatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
