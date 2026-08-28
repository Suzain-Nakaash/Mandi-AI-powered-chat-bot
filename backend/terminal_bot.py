import sys
import os
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt
from dotenv import load_dotenv

import data_store
import expense_engine
import llm_engine

# Load environment variables
load_dotenv()

console = Console()

# Initialize DB (creates schema and seeds mandis/commodities)
data_store.init_db()

def print_bot_message(message, title="Mandi Bot 🤖", style="bold green"):
    console.print(Panel(message, title=title, border_style=style, expand=False))

def check_env_keys():
    """Check if the user has configured the necessary API keys in .env"""
    missing = []
    if not os.getenv("AGMARKNET_API_KEY") or os.getenv("AGMARKNET_API_KEY") == "your_agmarknet_api_key_here":
        missing.append("AGMARKNET_API_KEY")
    if not os.getenv("OPENROUTER_API_KEY"):
        missing.append("OPENROUTER_API_KEY")
        
    if missing:
        msg = "[bold red]Warning: Missing API Configuration[/bold red]\n"
        msg += f"The following keys are missing in your `.env` file:\n- "
        msg += "\n- ".join(missing)
        msg += "\n\nThe bot will fail when parsing intents or fetching live data."
        print_bot_message(msg, title="Configuration Alert ⚠️", style="bold yellow")
        
    # Check ORS key separately to notify about fallback
    if not os.getenv("ORS_API_KEY"):
        print_bot_message("Note: ORS_API_KEY is missing. The bot will fallback to straight-line distance calculations instead of true driving distances.", title="Info ℹ️", style="bold blue")

def main():
    print_bot_message("Namaskara! Welcome to the Mandi AI Chatbot (Karnataka Prototype Phase 3).\nPowered by OpenRouter LLM. Type 'quit' to exit.")
    
    check_env_keys()
    
    commodities = data_store.get_all_commodities()
    comm_list_str = ", ".join([c[1] for c in commodities])
    
    while True:
        console.print("")
        user_input = Prompt.ask("[bold blue]You 👤[/bold blue]\n[bold cyan]How can I help you today?[/bold cyan]")
        
        if user_input.strip().lower() in ['quit', 'exit', 'q']:
            break
            
        print_bot_message("Understanding your request...")
        
        # 1. LLM Intent Extraction
        intent = llm_engine.extract_intent(user_input, comm_list_str)
        
        if not intent:
            print_bot_message("Sorry, I had trouble connecting to the AI brain (OpenRouter). Please check your key.", style="bold red")
            continue
            
        user_location = intent.get("location")
        commodity_name = intent.get("commodity")
        
        console.print(f"[dim]Parsed Intent -> Location: {user_location} | Commodity: {commodity_name}[/dim]")
        
        if not user_location or not commodity_name:
            print_bot_message("I couldn't quite catch both your location and the commodity you want. Please specify both!", style="bold yellow")
            continue
            
        # 2. Validate location
        coords = expense_engine.get_user_coordinates(user_location)
        if not coords:
            print_bot_message(f"Sorry, I don't recognize '{user_location}'. Please try a major city in Karnataka.", style="bold red")
            continue
            
        # 3. Fetch live prices from Agmarknet
        print_bot_message(f"Fetching live prices for {commodity_name} from Agmarknet (data.gov.in)...")
        success, msg = data_store.fetch_and_update_prices_from_api(commodity_name)
        if not success:
            print_bot_message(msg, style="bold red")
            # We don't continue here, we might still have old SQLite data to show.
            
        # 4. Calculate expenses and find cheapest mandi
        print_bot_message(f"Calculating estimated landed cost for {commodity_name} to {user_location}...")
        
        results, error = expense_engine.get_cheapest_mandi(user_location, commodity_name)
        
        if error:
            print_bot_message(error, style="bold red")
            continue
            
        if not results:
            print_bot_message(f"No results found for {commodity_name}.", style="bold red")
            continue
            
        # 5. Display the best result
        best = results[0]
        cost = best["cost_breakdown"]
        
        reply_msg = f"✅ The cheapest option for {best['commodity']} is [bold yellow]{best['mandi_name']}[/bold yellow].\n\n"
        reply_msg += f"Distance: {cost['distance_km']} km\n"
        reply_msg += f"Estimated Total Landed Cost: [bold green]₹{cost['total_cost']}[/bold green] per quintal."
        
        print_bot_message(reply_msg)
        
        # Display breakdown table
        table = Table(title="Cost Breakdown Estimate", show_header=True, header_style="bold magenta")
        table.add_column("Component", style="dim")
        table.add_column("Cost (₹ per quintal)", justify="right")
        
        table.add_row("Base Mandi Price", f"₹{cost['mandi_price']}")
        table.add_row(f"Transportation ({cost['distance_km']} km @ ₹3/km)", f"₹{cost['transportation_cost']}")
        table.add_row("Margin (1%)", f"₹{cost['margin']}")
        table.add_row("Taxes (5%)", f"₹{cost['tax']}")
        table.add_row("[bold]Total Delivery Rate[/bold]", f"[bold green]₹{cost['total_cost']}[/bold green]")
        
        console.print(table)
        
        # Next alternatives
        if len(results) > 1:
            alt = results[1]
            alt_cost = alt["cost_breakdown"]
            console.print(f"[dim]Next best alternative: {alt['mandi_name']} at ₹{alt_cost['total_cost']} per quintal ({alt_cost['distance_km']} km away)[/dim]")
            
        console.print("\n" + "-"*50)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[bold red]Exiting...[/bold red]")
        sys.exit(0)
