"""
MOBILE RMDS - Android Kivy Frontend
Manufacturing Design Studio Interface for Android Phones

Kenneth Musinguzi Katahoire - Rapid Engineering Institute

Install: pip install kivy requests google-auth

Run: python main.py
"""

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.popup import Popup
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.image import Image
from kivy.uix.progressbar import ProgressBar
from kivy.garden.matplotlib.backend_kivyagg import FigureCanvasKivyAgg
from kivy.core.window import Window
from kivy.network.urlrequest import UrlRequest
import json
import os
from datetime import datetime
import webbrowser

# Google OAuth
from google.auth.transport.requests import Request
from google.oauth2.service_account import Credentials

# Set window size (for development)
Window.size = (412, 915)  # Mobile dimensions

# API Configuration
API_BASE_URL = os.getenv("RMDS_API_URL", "http://localhost:8000")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "your-google-client-id.apps.googleusercontent.com")

# Color scheme
COLOR_PRIMARY = [0.91, 0.30, 0.24, 1]  # #E74C3C (red)
COLOR_SECONDARY = [0.40, 0.49, 0.92, 1]  # #667EEA (blue)
COLOR_SUCCESS = [0.16, 0.68, 0.38, 1]  # #27AE60 (green)
COLOR_DARK = [0.07, 0.07, 0.07, 1]  # #1a1a1a (dark)
COLOR_LIGHT = [0.93, 0.93, 0.93, 1]  # #eeeeee (light)

class RMDSApp(App):
    """Main Mobile RMDS Application"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.access_token = None
        self.current_user = None
        self.current_design = {}
        self.thermal_results = {}
        self.convergence_results = {}
    
    def build(self):
        """Build main app interface"""
        self.title = 'RMDS - Mobile Manufacturing Design'
        
        # Root layout
        root = BoxLayout(orientation='vertical', size_hint=(1, 1))
        root.canvas.before.clear()
        
        # If not authenticated, show login screen
        if not self.access_token:
            return self.build_login_screen()
        else:
            return self.build_main_screen()
    
    # ====================================================================
    # LOGIN SCREEN
    # ====================================================================
    
    def build_login_screen(self):
        """Google OAuth login screen"""
        layout = BoxLayout(orientation='vertical', padding=20, spacing=20)
        layout.canvas.before.clear()
        
        # Header
        header = BoxLayout(size_hint_y=0.3, orientation='vertical')
        title = Label(text='RMDS', font_size='48sp', bold=True, color=COLOR_PRIMARY)
        subtitle = Label(text='Manufacturing Design Studio\nDesign thermal furnaces in minutes', 
                         font_size='14sp', color=(0.5, 0.5, 0.5, 1))
        header.add_widget(title)
        header.add_widget(subtitle)
        layout.add_widget(header)
        
        # Spacing
        layout.add_widget(Label(size_hint_y=0.2))
        
        # Google Sign-In button
        google_btn = Button(
            text='Sign in with Google',
            background_color=COLOR_SECONDARY,
            size_hint_y=0.15,
            font_size='16sp'
        )
        google_btn.bind(on_press=self.google_login)
        layout.add_widget(google_btn)
        
        # Info text
        info = Label(
            text='Sign in to:\n• Design thermal furnaces\n• Get Claude AI suggestions\n• Export BOMs and schematics',
            font_size='12sp',
            color=(0.6, 0.6, 0.6, 1),
            size_hint_y=0.3
        )
        layout.add_widget(info)
        
        return layout
    
    def google_login(self, instance):
        """Initiate Google OAuth login"""
        auth_url = f"https://accounts.google.com/o/oauth2/v2/auth?client_id={GOOGLE_CLIENT_ID}&redirect_uri=http://localhost:8000/auth&response_type=code&scope=openid email profile"
        webbrowser.open(auth_url)
        
        # In production, use google-auth-oauthlib for better flow
        # For now, show popup asking for manual token entry
        popup_layout = BoxLayout(orientation='vertical', padding=10, spacing=10)
        
        popup_layout.add_widget(Label(text='Enter Google ID Token:', size_hint_y=0.2))
        
        token_input = TextInput(
            text='',
            multiline=True,
            size_hint_y=0.6,
            font_name='RobotoMono'
        )
        popup_layout.add_widget(token_input)
        
        def verify_token(instance):
            self.verify_token(token_input.text)
            popup.dismiss()
        
        btn_layout = BoxLayout(size_hint_y=0.2, spacing=10)
        btn_layout.add_widget(Button(text='Verify', on_press=verify_token))
        btn_layout.add_widget(Button(text='Cancel', on_press=lambda x: popup.dismiss()))
        popup_layout.add_widget(btn_layout)
        
        popup = Popup(title='Google Sign In', content=popup_layout, size_hint=(0.9, 0.9))
        popup.open()
    
    def verify_token(self, token):
        """Verify Google token with backend"""
        def on_success(req, result):
            self.access_token = result.get('access_token')
            self.current_user = {
                'user_id': result.get('user_id'),
                'email': result.get('email')
            }
            self.root.clear_widgets()
            self.root.add_widget(self.build_main_screen())
        
        def on_error(req, result):
            popup = Popup(
                title='Login Failed',
                content=Label(text=f'Error: {result}'),
                size_hint=(0.8, 0.3)
            )
            popup.open()
        
        payload = json.dumps({'id_token': token})
        
        UrlRequest(
            f"{API_BASE_URL}/auth/google",
            req_body=payload,
            req_headers={'Content-Type': 'application/json'},
            on_success=on_success,
            on_error=on_error
        )
    
    # ====================================================================
    # MAIN SCREEN (After Login)
    # ====================================================================
    
    def build_main_screen(self):
        """Main app interface after login"""
        root = BoxLayout(orientation='vertical', size_hint=(1, 1))
        
        # Top navigation bar
        nav_bar = BoxLayout(size_hint_y=0.08, spacing=5, padding=5)
        nav_bar.canvas.before.clear()
        
        nav_bar.add_widget(Button(
            text='Design',
            background_color=COLOR_PRIMARY,
            on_press=self.show_design_screen
        ))
        nav_bar.add_widget(Button(
            text='Thermal',
            background_color=COLOR_PRIMARY,
            on_press=self.show_thermal_screen
        ))
        nav_bar.add_widget(Button(
            text='AI Assist',
            background_color=COLOR_SECONDARY,
            on_press=self.show_ai_screen
        ))
        nav_bar.add_widget(Button(
            text='Profile',
            background_color=COLOR_PRIMARY,
            on_press=self.show_profile_screen
        ))
        
        root.add_widget(nav_bar)
        
        # Main content area
        self.content_area = BoxLayout(size_hint_y=0.92)
        root.add_widget(self.content_area)
        
        # Show design screen by default
        self.show_design_screen(None)
        
        return root
    
    def show_design_screen(self, instance):
        """Manufacturing design input screen"""
        self.content_area.clear_widgets()
        
        scroll = ScrollView(size_hint=(1, 1))
        layout = GridLayout(cols=1, spacing=10, padding=10, size_hint_y=None)
        layout.bind(minimum_height=layout.setter('height'))
        
        # Title
        layout.add_widget(Label(text='Manufacturing Design', size_hint_y=None, height=40, bold=True, font_size='18sp'))
        
        # Factory Layout Section
        layout.add_widget(Label(text='Factory Layout', size_hint_y=None, height=30, bold=True))
        
        self.factory_name = TextInput(
            hint_text='Design name',
            size_hint_y=None,
            height=40
        )
        layout.add_widget(self.factory_name)
        
        # Production target
        self.production_target = TextInput(
            hint_text='Production target (kg/hr)',
            input_filter='float',
            text='500',
            size_hint_y=None,
            height=40
        )
        layout.add_widget(self.production_target)
        
        # Budget
        self.budget = TextInput(
            hint_text='Equipment budget ($)',
            input_filter='float',
            text='50000',
            size_hint_y=None,
            height=40
        )
        layout.add_widget(self.budget)
        
        # Thermal Section
        layout.add_widget(Label(text='Thermal Furnace', size_hint_y=None, height=30, bold=True, color=COLOR_SECONDARY))
        
        self.target_temp = TextInput(
            hint_text='Target temperature (°C)',
            input_filter='float',
            text='1000',
            size_hint_y=None,
            height=40
        )
        layout.add_widget(self.target_temp)
        
        # Refractory type
        self.refractory_spinner = Spinner(
            text='brick',
            values=('brick', 'ceramic'),
            size_hint_y=None,
            height=40
        )
        layout.add_widget(self.refractory_spinner)
        
        # Toggles for retrofits
        retrofit_layout = GridLayout(cols=2, spacing=5, size_hint_y=None, height=50)
        
        self.niron_toggle = ToggleButton(
            text='Niron Magnet\n(+$3K)',
            size_hint_y=None,
            height=50
        )
        retrofit_layout.add_widget(self.niron_toggle)
        
        self.insulation_toggle = ToggleButton(
            text='Enhanced Insulation\n(+$2.2K)',
            size_hint_y=None,
            height=50
        )
        retrofit_layout.add_widget(self.insulation_toggle)
        
        layout.add_widget(retrofit_layout)
        
        # Calculate buttons
        button_layout = GridLayout(cols=2, spacing=10, size_hint_y=None, height=50)
        
        calc_thermal_btn = Button(
            text='Calculate Thermal',
            background_color=COLOR_SUCCESS,
            size_hint_y=None,
            height=50
        )
        calc_thermal_btn.bind(on_press=self.calculate_thermal)
        button_layout.add_widget(calc_thermal_btn)
        
        calc_convergence_btn = Button(
            text='Find Optimal Design',
            background_color=COLOR_SECONDARY,
            size_hint_y=None,
            height=50
        )
        calc_convergence_btn.bind(on_press=self.calculate_convergence)
        button_layout.add_widget(calc_convergence_btn)
        
        layout.add_widget(button_layout)
        
        # Save design
        save_btn = Button(
            text='Save Design',
            background_color=COLOR_PRIMARY,
            size_hint_y=None,
            height=50
        )
        save_btn.bind(on_press=self.save_design)
        layout.add_widget(save_btn)
        
        scroll.add_widget(layout)
        self.content_area.add_widget(scroll)
    
    def calculate_thermal(self, instance):
        """Call thermal calculation API"""
        payload = {
            "target_temp": float(self.target_temp.text or 1000),
            "refractory_type": self.refractory_spinner.text,
            "thickness_meters": 0.20,
            "volume_m3": 1.0,
            "input_power_kw": 30,
            "has_niron": self.niron_toggle.state == 'down',
            "has_enhanced_insulation": self.insulation_toggle.state == 'down',
            "ambient_temp": 35
        }
        
        def on_success(req, result):
            self.thermal_results = result
            self.show_thermal_results(result)
        
        def on_error(req, result):
            print(f"Error: {result}")
        
        UrlRequest(
            f"{API_BASE_URL}/api/thermal/calculate",
            req_body=json.dumps(payload),
            req_headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {self.access_token}'
            },
            on_success=on_success,
            on_error=on_error
        )
    
    def show_thermal_results(self, results):
        """Display thermal calculation results"""
        self.content_area.clear_widgets()
        
        layout = BoxLayout(orientation='vertical', padding=10, spacing=10)
        
        layout.add_widget(Label(
            text='Thermal Analysis Results',
            size_hint_y=0.1,
            bold=True,
            font_size='16sp'
        ))
        
        results_text = f"""
Heat Loss: {results.get('heat_loss_kw', 0):.1f} kW

Efficiency: {results.get('efficiency', 0)*100:.1f}%

Warm-up Time: {results.get('time_to_temp_hours', 0):.1f} hours

Annual Energy Cost: ${results.get('annual_energy_cost', 0):.0f}

Retrofit Payback: {results.get('payback_months', 0):.1f} months
        """
        
        layout.add_widget(Label(
            text=results_text,
            size_hint_y=0.6,
            font_name='RobotoMono',
            font_size='12sp'
        ))
        
        back_btn = Button(
            text='Back',
            background_color=COLOR_PRIMARY,
            size_hint_y=0.1
        )
        back_btn.bind(on_press=self.show_design_screen)
        layout.add_widget(back_btn)
        
        self.content_area.add_widget(layout)
    
    def calculate_convergence(self, instance):
        """Calculate convergence surface (optimal design)"""
        payload = {
            "factory_layout": {"furnace": [100, 100], "motor": [200, 100]},
            "component_selections": {"element": "elem1", "motor": "motor1"},
            "production_target_kg_hr": float(self.production_target.text or 500),
            "cost_budget": float(self.budget.text or 50000)
        }
        
        def on_success(req, result):
            self.convergence_results = result
            self.show_convergence_results(result)
        
        def on_error(req, result):
            print(f"Error: {result}")
        
        UrlRequest(
            f"{API_BASE_URL}/api/design/convergence-surface",
            req_body=json.dumps(payload),
            req_headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {self.access_token}'
            },
            on_success=on_success,
            on_error=on_error
        )
    
    def show_convergence_results(self, results):
        """Display convergence surface results"""
        self.content_area.clear_widgets()
        
        scroll = ScrollView()
        layout = GridLayout(cols=1, spacing=10, padding=10, size_hint_y=None)
        layout.bind(minimum_height=layout.setter('height'))
        
        layout.add_widget(Label(
            text='Design Optimization Results',
            size_hint_y=None,
            height=40,
            bold=True,
            font_size='16sp'
        ))
        
        convergence_val = results.get('convergence_value', 0)
        optimal = 0.7308  # ζ₃/ζ₂
        
        results_text = f"""
Convergence Value: {convergence_val:.4f}
Optimal: {optimal:.4f}

Efficiency Score: {results.get('efficiency_score', 0):.1%}
Cost Score: {results.get('cost_score', 0):.1%}
Overall Score: {results.get('overall_score', 0):.1%}

Optimization Status:
{results.get('optimization_suggested', 'Good design')}
        """
        
        layout.add_widget(Label(
            text=results_text,
            size_hint_y=None,
            height=300,
            font_name='RobotoMono',
            font_size='11sp'
        ))
        
        layout.add_widget(Label(
            text='Recommendations:',
            size_hint_y=None,
            height=30,
            bold=True
        ))
        
        for rec in results.get('improvement_recommendations', []):
            layout.add_widget(Label(
                text=f"• {rec}",
                size_hint_y=None,
                height=30,
                font_size='10sp'
            ))
        
        back_btn = Button(
            text='Back to Design',
            background_color=COLOR_PRIMARY,
            size_hint_y=None,
            height=50
        )
        back_btn.bind(on_press=self.show_design_screen)
        layout.add_widget(back_btn)
        
        scroll.add_widget(layout)
        self.content_area.add_widget(scroll)
    
    # ====================================================================
    # THERMAL SCREEN
    # ====================================================================
    
    def show_thermal_screen(self, instance):
        """Dedicated thermal design screen"""
        self.content_area.clear_widgets()
        layout = BoxLayout(orientation='vertical', padding=10, spacing=10)
        
        layout.add_widget(Label(
            text='Thermal Furnace Design',
            size_hint_y=0.1,
            bold=True,
            font_size='16sp'
        ))
        
        layout.add_widget(Label(
            text='Analyze heat loss, efficiency, and retrofit options',
            size_hint_y=0.05,
            font_size='11sp',
            color=(0.6, 0.6, 0.6, 1)
        ))
        
        # Show last thermal results
        if self.thermal_results:
            self.show_thermal_results(self.thermal_results)
        else:
            layout.add_widget(Label(
                text='No thermal results yet.\nGo to Design screen to calculate.',
                size_hint_y=0.8,
                font_size='12sp'
            ))
            
            design_btn = Button(
                text='Go to Design',
                background_color=COLOR_SECONDARY,
                size_hint_y=0.1
            )
            design_btn.bind(on_press=self.show_design_screen)
            layout.add_widget(design_btn)
        
        self.content_area.add_widget(layout)
    
    # ====================================================================
    # AI ASSISTANCE SCREEN
    # ====================================================================
    
    def show_ai_screen(self, instance):
        """AI assistance screen (Claude + ChatGPT)"""
        self.content_area.clear_widgets()
        
        scroll = ScrollView()
        layout = GridLayout(cols=1, spacing=10, padding=10, size_hint_y=None)
        layout.bind(minimum_height=layout.setter('height'))
        
        layout.add_widget(Label(
            text='AI Manufacturing Assistant',
            size_hint_y=None,
            height=40,
            bold=True,
            font_size='16sp'
        ))
        
        # Query input
        self.ai_query = TextInput(
            hint_text='Ask Claude or ChatGPT about your design...',
            multiline=True,
            size_hint_y=None,
            height=100
        )
        layout.add_widget(self.ai_query)
        
        # AI selection
        ai_layout = GridLayout(cols=3, spacing=5, size_hint_y=None, height=50)
        
        self.claude_toggle = ToggleButton(
            text='Claude',
            state='down',
            size_hint_y=None,
            height=50
        )
        ai_layout.add_widget(self.claude_toggle)
        
        self.gpt_toggle = ToggleButton(
            text='ChatGPT',
            size_hint_y=None,
            height=50
        )
        ai_layout.add_widget(self.gpt_toggle)
        
        self.dual_toggle = ToggleButton(
            text='Both',
            size_hint_y=None,
            height=50
        )
        ai_layout.add_widget(self.dual_toggle)
        
        layout.add_widget(ai_layout)
        
        # Ask button
        ask_btn = Button(
            text='Ask AI',
            background_color=COLOR_SUCCESS,
            size_hint_y=None,
            height=50
        )
        ask_btn.bind(on_press=self.ask_ai)
        layout.add_widget(ask_btn)
        
        # Response area (will be populated after ask)
        self.ai_response_area = Label(
            text='Ask a question to get started',
            size_hint_y=None,
            height=200,
            font_size='11sp'
        )
        layout.add_widget(self.ai_response_area)
        
        scroll.add_widget(layout)
        self.content_area.add_widget(scroll)
    
    def ask_ai(self, instance):
        """Call AI API"""
        query = self.ai_query.text
        if not query:
            return
        
        # Determine which AI to use
        use_claude = self.claude_toggle.state == 'down'
        use_gpt = self.gpt_toggle.state == 'down'
        use_dual = self.dual_toggle.state == 'down'
        
        if use_dual:
            endpoint = "/api/ai/dual-perspective"
        elif use_gpt:
            endpoint = "/api/ai/gpt"
        else:
            endpoint = "/api/ai/claude"
        
        payload = {
            "query": query,
            "context": self.thermal_results or {},
            "use_claude": use_claude
        }
        
        def on_success(req, result):
            if use_dual:
                response_text = f"""Claude says:
{result.get('claude_perspective', '')}

ChatGPT says:
{result.get('gpt_perspective', '')}

Unified Recommendation (ζ convergence):
{result.get('unified_recommendation', '')}

Confidence: {result.get('convergence_confidence', 0):.1%}"""
            else:
                response_text = result.get('response_text', 'No response')
            
            self.ai_response_area.text = response_text
        
        def on_error(req, result):
            self.ai_response_area.text = f"Error: {result}"
        
        UrlRequest(
            f"{API_BASE_URL}{endpoint}",
            req_body=json.dumps(payload),
            req_headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {self.access_token}'
            },
            on_success=on_success,
            on_error=on_error
        )
    
    # ====================================================================
    # PROFILE SCREEN
    # ====================================================================
    
    def show_profile_screen(self, instance):
        """User profile screen"""
        self.content_area.clear_widgets()
        
        layout = BoxLayout(orientation='vertical', padding=20, spacing=20)
        
        layout.add_widget(Label(
            text='User Profile',
            size_hint_y=0.1,
            bold=True,
            font_size='16sp'
        ))
        
        if self.current_user:
            profile_text = f"""
Email: {self.current_user.get('email', 'N/A')}

User ID: {self.current_user.get('user_id', 'N/A')}

API Status: Connected

Mathematical Constants:
ζ₃/ζ₂ = 0.7308 (optimal convergence)

Deployment:
Backend: {API_BASE_URL}
            """
        else:
            profile_text = "Not logged in"
        
        layout.add_widget(Label(
            text=profile_text,
            size_hint_y=0.6,
            font_name='RobotoMono',
            font_size='11sp'
        ))
        
        logout_btn = Button(
            text='Sign Out',
            background_color=COLOR_PRIMARY,
            size_hint_y=0.15
        )
        logout_btn.bind(on_press=self.logout)
        layout.add_widget(logout_btn)
        
        self.content_area.add_widget(layout)
    
    def logout(self, instance):
        """Sign out user"""
        self.access_token = None
        self.current_user = None
        self.root.clear_widgets()
        self.root.add_widget(self.build_login_screen())
    
    # ====================================================================
    # UTILITY METHODS
    # ====================================================================
    
    def save_design(self, instance):
        """Save current design to backend"""
        design_data = {
            "name": self.factory_name.text or "Untitled Design",
            "target_temp": float(self.target_temp.text or 1000),
            "production_target": float(self.production_target.text or 500),
            "budget": float(self.budget.text or 50000),
            "has_niron": self.niron_toggle.state == 'down',
            "has_insulation": self.insulation_toggle.state == 'down',
            "thermal_results": self.thermal_results,
            "convergence_results": self.convergence_results,
            "saved_at": datetime.utcnow().isoformat()
        }
        
        def on_success(req, result):
            popup = Popup(
                title='Design Saved',
                content=Label(text=f"Design ID: {result.get('design_id', 'N/A')}"),
                size_hint=(0.8, 0.3)
            )
            popup.open()
        
        def on_error(req, result):
            print(f"Save error: {result}")
        
        UrlRequest(
            f"{API_BASE_URL}/api/designs/save",
            req_body=json.dumps(design_data),
            req_headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {self.access_token}'
            },
            on_success=on_success,
            on_error=on_error
        )

if __name__ == '__main__':
    RMDSApp().run()
