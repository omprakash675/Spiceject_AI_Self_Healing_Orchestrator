import configparser
import os

def read_config(section, key, fallback=None):
    config = configparser.ConfigParser()
    current_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.dirname(current_dir)
    config_path = os.path.join(root_dir, 'config.ini')
    
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Could not find config.ini at: {config_path}")
        
    config.read(config_path)
    return config.get(section, key, fallback=fallback)