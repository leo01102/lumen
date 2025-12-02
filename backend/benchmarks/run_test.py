# backend/benchmarks/run_test.py

import requests
import os
import base64
import json
import numpy as np
from collections import defaultdict

# --- CONFIGURACIÓN ---
API_URL = "http://localhost:8000/interact"
AUDIO_FOLDER = "audio_samples"
NUM_RUNS_PER_FILE = 3 # número de veces que se probará cada archivo de audio

def run_performance_test():
    print("--- INICIANDO PRUEBA DE RENDIMIENTO DEL BACKEND ---")
    
    audio_files = [f for f in os.listdir(AUDIO_FOLDER) if f.endswith(('.wav', '.mp3'))]
    if not audio_files:
        print(f"ERROR: No se encontraron archivos de audio en la carpeta '{AUDIO_FOLDER}'.")
        print("       Por favor, añade algunos archivos de audio de prueba (ej. 7-10 segundos).")
        return

    print(f"Se encontraron {len(audio_files)} archivos de audio para la prueba.")
    
    # defaultdict para almacenar listas de duraciones para cada clave de profiling
    profiled_durations = defaultdict(list)

    for audio_file in audio_files:
        file_path = os.path.join(AUDIO_FOLDER, audio_file)
        print(f"\nProbando archivo: {audio_file} ({NUM_RUNS_PER_FILE} veces)...")
        
        with open(file_path, "rb") as f:
            audio_bytes = f.read()
        
        audio_b64 = base64.b64encode(audio_bytes).decode('utf-8')

        payload = {
            "session_id": 1,
            "audio_b64": audio_b64,
            "facial_emotion": {"stable_dominant_emotion": "neutral", "average_scores": {}},
            "chat_history": [],
            "long_term_memory": {}
        }
        
        for i in range(NUM_RUNS_PER_FILE):
            try:
                response = requests.post(API_URL, json=payload, timeout=30)
                response.raise_for_status()
                
                data = response.json()
                profiling_data = data.get("profiling_data")
                
                if profiling_data:
                    total_duration = profiling_data.get("total_interaction_duration_s")
                    print(f"  Run {i+1}: OK - Duración total: {total_duration:.4f} segundos.")
                    
                    # almacenar cada métrica de profiling
                    for key, value in profiling_data.items():
                        profiled_durations[key].append(value)
                else:
                    print(f"  Run {i+1}: ERROR - La respuesta no incluyó datos de profiling.")

            except requests.exceptions.RequestException as e:
                print(f"  Run {i+1}: FALLÓ - Error en la solicitud a la API: {e}")

    total_runs = len(profiled_durations.get("total_interaction_duration_s", []))
    if not total_runs:
        print("\nNo se pudo recolectar ningún dato de rendimiento.")
        return

    # --- CÁLCULO Y PRESENTACIÓN DE RESULTADOS DETALLADOS ---
    print("\n\n--- RESULTADOS FINALES DE LA PRUEBA DE RENDIMIENTO ---")
    print(f"Número total de ejecuciones exitosas: {total_runs}")
    print("-" * 60)
    print(f"{'Componente del Proceso':<40} | {'Promedio (s)':<15} | {'σ (s)':<15}")
    print("-" * 60)

    key_order = [
        'transcription_duration_s',
        'llm_response_duration_s',
        'tts_synthesis_duration_s',
        'vocal_analysis_duration_s',
        'memory_extraction_duration_s'
    ]

    key_to_name = {
        'transcription_duration_s': 'Speech-to-Text (Deepgram API)',
        'llm_response_duration_s': 'LLM Response (Groq API)',
        'tts_synthesis_duration_s': 'Text-to-Speech (Edge-TTS)',
        'vocal_analysis_duration_s': 'Vocal Emotion Analysis (Local ONNX)',
        'memory_extraction_duration_s': 'Memory Extraction (Groq API)',
        'total_interaction_duration_s': 'Total Backend Latency'
    }
    
    calculated_total = 0.0

    # imprimir resultados
    for key in key_order:
        if key in profiled_durations:
            durations = profiled_durations[key]
            promedio = np.mean(durations)
            desviacion_estandar = np.std(durations)
            calculated_total += promedio
            
            name = key_to_name.get(key, key)
            print(f"{name:<40} | {promedio:<15.4f} | {desviacion_estandar:<15.4f}")
    
    # calcular y mostrar "otros"
    total_avg = np.mean(profiled_durations.get("total_interaction_duration_s", [0]))
    other_avg = total_avg - calculated_total
    print(f"{'Other (DB, logic, overhead)':<40} | {other_avg:<15.4f} | {'N/A':<15}")

    print("-" * 60)

    # imprimir total medido para verificar
    total_std = np.std(profiled_durations.get("total_interaction_duration_s", [0]))
    total_name = key_to_name['total_interaction_duration_s']
    print(f"\033[1m{total_name:<40} | {total_avg:<15.4f} | {total_std:<15.4f}\033[0m")
    print("-" * 60)

if __name__ == "__main__":
    if not os.path.exists(AUDIO_FOLDER):
        print(f"ERROR: La carpeta '{AUDIO_FOLDER}' no existe en el directorio actual.")
        print("       Asegúrate de ejecutar este script desde la carpeta 'backend/benchmarks/'.")
    else:
        run_performance_test()