#!/usr/bin/env python3
"""
ARBITER - Price Integrity Agent
Entry point principal del sistema.

Uso:
    python main.py ingest --file prices.csv
    python main.py monitor --sku SKU123
    python main.py chaos --simulations 100
    python main.py server --port 8000
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger("ARBITER")


def setup_environment():
    """Configura el entorno y carga variables."""
    from dotenv import load_dotenv
    load_dotenv()
    
    # Agregar el directorio actual al path
    sys.path.insert(0, str(Path(__file__).parent))


def cmd_ingest(args):
    """Comando: Auditar archivo de precios."""
    from decimal import Decimal
    import json
    import csv
    
    from core.schemas import PriceCandidate, PriceBatch
    from auditors.ingest_guard import IngestGuard
    from storage.price_history import PriceHistoryRepository
    from storage.audit_log import AuditLogRepository
    
    logger.info(f"Procesando archivo: {args.file}")
    
    # Cargar candidatos desde archivo
    candidates = []
    filepath = Path(args.file)
    
    if filepath.suffix == '.csv':
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    candidate = PriceCandidate(
                        sku=row['sku'],
                        new_price=Decimal(row['new_price']),
                        cost=Decimal(row['cost']),
                        category=row.get('category', 'default'),
                        user_id=row.get('user_id', 'system'),
                        is_liquidation=row.get('is_liquidation', '').lower() == 'true',
                    )
                    candidates.append(candidate)
                except Exception as e:
                    logger.warning(f"Error en fila {row}: {e}")
    
    elif filepath.suffix == '.json':
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
            for item in data:
                try:
                    candidate = PriceCandidate(**item)
                    candidates.append(candidate)
                except Exception as e:
                    logger.warning(f"Error en item {item}: {e}")
    
    else:
        logger.error(f"Formato no soportado: {filepath.suffix}")
        sys.exit(1)
    
    logger.info(f"Cargados {len(candidates)} candidatos")
    
    # Crear batch y procesar
    batch = PriceBatch(
        candidates=candidates,
        submitted_by=args.user or "cli",
        source="CSV" if filepath.suffix == '.csv' else "JSON",
    )
    
    # Inicializar auditor
    guard = IngestGuard(
        price_history_repo=PriceHistoryRepository() if not args.no_history else None,
        audit_log_repo=AuditLogRepository() if not args.no_log else None,
    )
    
    # Ejecutar auditoría
    result = guard.validate_batch(batch)
    
    # Mostrar resultados
    print("\n" + "="*60)
    print("RESULTADO DE AUDITORÍA")
    print("="*60)
    print(f"Total procesados: {result.total_processed}")
    print(f"Aprobados:        {result.approved} ({result.approval_rate:.1%})")
    print(f"Rechazados:       {result.rejected}")
    print(f"Pendientes:       {result.pending_review}")
    print(f"Tiempo:           {result.processing_time_ms:.1f} ms")
    print("="*60)
    
    # Detalles de rechazos
    if result.rejected > 0:
        print("\nDETALLE DE RECHAZOS:")
        for r in result.results:
            if r.status.value == "REJECTED":
                print(f"  • {r.sku}: {r.blocked_reason}")
    
    # Guardar resultado si se especifica
    if args.output:
        output_data = {
            "batch_id": result.batch_id,
            "summary": {
                "total": result.total_processed,
                "approved": result.approved,
                "rejected": result.rejected,
                "pending": result.pending_review,
            },
            "results": [r.model_dump(mode='json') for r in result.results]
        }
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, default=str)
        logger.info(f"Resultado guardado en: {args.output}")
    
    return 0 if result.rejected == 0 else 1


def cmd_monitor(args):
    """Comando: Verificar consistencia de precios."""
    from auditors.consistency_monitor import ConsistencyMonitor
    
    logger.info("Iniciando monitor de consistencia")
    
    monitor = ConsistencyMonitor()
    
    if args.sku:
        # Verificar SKU específico
        async def check_single():
            report = await monitor.check_sku(args.sku)
            print(f"\nSKU: {args.sku}")
            print(f"Discrepancias: {report.discrepancies_found}")
            for d in report.discrepancies:
                print(f"  • {d.type}: Delta {d.delta_percentage:.2f}%")
            return report
        
        asyncio.run(check_single())
    
    elif args.scheduled:
        # Ejecutar como CRON job
        from apscheduler.schedulers.blocking import BlockingScheduler
        
        scheduler = BlockingScheduler()
        
        async def scheduled_check():
            report = await monitor.run_scheduled_check()
            logger.info(f"Check completado: {report.skus_checked} SKUs, {report.discrepancies_found} discrepancias")
        
        def run_check():
            asyncio.run(scheduled_check())
        
        scheduler.add_job(
            run_check,
            'interval',
            minutes=args.interval or 10,
            id='consistency_check'
        )
        
        logger.info(f"Monitor programado cada {args.interval or 10} minutos. Ctrl+C para salir.")
        
        try:
            scheduler.start()
        except KeyboardInterrupt:
            logger.info("Monitor detenido")
    
    else:
        logger.error("Especifique --sku o --scheduled")
        return 1
    
    return 0


def cmd_chaos(args):
    """Comando: Ejecutar pruebas de Chaos Monkey."""
    from auditors.chaos_monkey import ChaosMonkey
    from simulation.cart_generator import CartGenerator
    from simulation.promo_engine import PromoEngine
    from simulation.price_calculator import PriceCalculator
    
    logger.info(f"Iniciando Chaos Monkey con {args.simulations} simulaciones")
    
    # Inicializar componentes
    cart_gen = CartGenerator()
    promo_engine = PromoEngine()
    price_calc = PriceCalculator(promo_engine)
    
    monkey = ChaosMonkey(
        promo_engine=promo_engine,
        cart_generator=cart_gen,
        price_calculator=price_calc,
    )
    
    # Ejecutar test
    report = monkey.run_chaos_test(n_simulations=args.simulations)
    
    # Mostrar resultados
    print("\n" + "="*60)
    print("🐒 CHAOS MONKEY REPORT")
    print("="*60)
    print(f"Simulaciones:     {report.total_simulations}")
    print(f"Productos:        {report.products_tested}")
    print(f"Promos testeadas: {report.promos_tested}")
    print(f"Violaciones:      {report.violations_found}")
    print(f"Kill Switch:      {'ACTIVADO' if report.kill_switch_triggered else 'NO'}")
    print(f"Pérdida máxima:   ${report.max_loss_detected:,.0f}")
    print(f"Margen promedio:  {float(report.avg_margin_tested):.1%}")
    print("="*60)
    
    if report.violations:
        print("\nVIOLACIONES DETECTADAS:")
        for v in report.violations[:10]:  # Mostrar máximo 10
            print(f"  • {v.sku}: Pérdida ${v.loss_per_unit:,.0f}/unidad")
            print(f"    Promos: {', '.join(v.promos_applied[:3])}")
    
    if report.promos_disabled:
        print("\nPROMOCIONES DESACTIVADAS:")
        for p in report.promos_disabled:
            print(f"  • {p}")
    
    return 0 if not report.kill_switch_triggered else 1


def cmd_init_db(args):
    """Comando: Inicializar base de datos."""
    from storage.database import init_db
    
    logger.info("Inicializando base de datos...")
    init_db()
    logger.info("Base de datos inicializada correctamente")
    return 0


def main():
    """Entry point principal."""
    setup_environment()
    
    parser = argparse.ArgumentParser(
        description="ARBITER - Price Integrity Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Comandos disponibles')
    
    # === Comando: ingest ===
    ingest_parser = subparsers.add_parser('ingest', help='Auditar archivo de precios')
    ingest_parser.add_argument('--file', '-f', required=True, help='Archivo CSV/JSON con precios')
    ingest_parser.add_argument('--user', '-u', help='Usuario que envía')
    ingest_parser.add_argument('--output', '-o', help='Archivo de salida para resultados')
    ingest_parser.add_argument('--no-history', action='store_true', help='No consultar historial')
    ingest_parser.add_argument('--no-log', action='store_true', help='No guardar logs de rechazo')
    
    # === Comando: monitor ===
    monitor_parser = subparsers.add_parser('monitor', help='Verificar consistencia de precios')
    monitor_parser.add_argument('--sku', help='SKU específico a verificar')
    monitor_parser.add_argument('--scheduled', action='store_true', help='Ejecutar como CRON')
    monitor_parser.add_argument('--interval', type=int, default=10, help='Intervalo en minutos')
    
    # === Comando: chaos ===
    chaos_parser = subparsers.add_parser('chaos', help='Ejecutar Chaos Monkey')
    chaos_parser.add_argument('--simulations', '-n', type=int, default=100, help='Número de simulaciones')
    
    # === Comando: init-db ===
    initdb_parser = subparsers.add_parser('init-db', help='Inicializar base de datos')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 0
    
    # Ejecutar comando
    commands = {
        'ingest': cmd_ingest,
        'monitor': cmd_monitor,
        'chaos': cmd_chaos,
        'init-db': cmd_init_db,
    }
    
    return commands[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
