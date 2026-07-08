#!/bin/bash

# CodeSync Academy - Startup Script
# This script helps start the entire LMS platform

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}"
echo "╔═══════════════════════════════════════════════════════════════╗"
echo "║                                                               ║"
echo "║   ██████╗ ██████╗ ██████╗ ███████╗███████╗██╗   ██╗███╗   ██╗ ║"
echo "║  ██╔════╝██╔═══██╗██╔══██╗██╔════╝██╔════╝╚██╗ ██╔╝████╗  ██║ ║"
echo "║  ██║     ██║   ██║██║  ██║█████╗  ███████╗ ╚████╔╝ ██╔██╗ ██║ ║"
echo "║  ██║     ██║   ██║██║  ██║██╔══╝  ╚════██║  ╚██╔╝  ██║╚██╗██║ ║"
echo "║  ╚██████╗╚██████╔╝██████╔╝███████╗███████║   ██║   ██║ ╚████║ ║"
echo "║   ╚═════╝ ╚═════╝ ╚═════╝ ╚══════╝╚══════╝   ╚═╝   ╚═╝  ╚═══╝ ║"
echo "║                                                               ║"
echo "║              A C A D E M Y    L M S                           ║"
echo "║       \"Transforming Zambia's Digital Future\"                  ║"
echo "║                                                               ║"
echo "╚═══════════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# Function to check if Docker is running
check_docker() {
    if ! docker info > /dev/null 2>&1; then
        echo -e "${RED}Error: Docker is not running. Please start Docker first.${NC}"
        exit 1
    fi
}

# Function to check if docker-compose is available
check_docker_compose() {
    if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
        echo -e "${RED}Error: docker-compose is not installed.${NC}"
        exit 1
    fi
}

# Function to start services
start_services() {
    echo -e "${YELLOW}Starting CodeSync Academy services...${NC}"

    if command -v docker-compose &> /dev/null; then
        docker-compose up -d --build
    else
        docker compose up -d --build
    fi

    echo -e "${GREEN}Services started successfully!${NC}"
}

# Function to show service URLs
show_urls() {
    echo ""
    echo -e "${GREEN}╔═══════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║                    Service URLs                               ║${NC}"
    echo -e "${GREEN}╠═══════════════════════════════════════════════════════════════╣${NC}"
    echo -e "${GREEN}║  Website (Public):      ${NC}http://localhost:14000              ${GREEN}║${NC}"
    echo -e "${GREEN}║  Student Portal:        ${NC}http://localhost:14001              ${GREEN}║${NC}"
    echo -e "${GREEN}║  Admin Panel:           ${NC}http://localhost:14002              ${GREEN}║${NC}"
    echo -e "${GREEN}║  API Documentation:     ${NC}http://localhost:14003/docs         ${GREEN}║${NC}"
    echo -e "${GREEN}║  API (Direct):          ${NC}http://localhost:14003              ${GREEN}║${NC}"
    echo -e "${GREEN}╚═══════════════════════════════════════════════════════════════╝${NC}"
    echo ""
    echo -e "${YELLOW}Default Admin Credentials:${NC}"
    echo -e "  Email:    admin@codesync.co.zm"
    echo -e "  Password: CodeSync@2024"
    echo ""
    echo -e "${BLUE}Tip: Run 'docker-compose logs -f' to view service logs${NC}"
}

# Function to stop services
stop_services() {
    echo -e "${YELLOW}Stopping CodeSync Academy services...${NC}"

    if command -v docker-compose &> /dev/null; then
        docker-compose down
    else
        docker compose down
    fi

    echo -e "${GREEN}Services stopped.${NC}"
}

# Function to show logs
show_logs() {
    if command -v docker-compose &> /dev/null; then
        docker-compose logs -f
    else
        docker compose logs -f
    fi
}

# Function to run migrations
run_migrations() {
    echo -e "${YELLOW}Running database migrations...${NC}"

    if command -v docker-compose &> /dev/null; then
        docker-compose exec api alembic upgrade head
    else
        docker compose exec api alembic upgrade head
    fi

    echo -e "${GREEN}Migrations completed.${NC}"
}

# Main script
case "${1:-start}" in
    start)
        check_docker
        check_docker_compose
        start_services
        echo -e "${YELLOW}Waiting for services to be ready...${NC}"
        sleep 10
        show_urls
        ;;
    stop)
        check_docker
        stop_services
        ;;
    restart)
        check_docker
        stop_services
        start_services
        sleep 10
        show_urls
        ;;
    logs)
        check_docker
        show_logs
        ;;
    migrate)
        check_docker
        run_migrations
        ;;
    urls)
        show_urls
        ;;
    *)
        echo "Usage: $0 {start|stop|restart|logs|migrate|urls}"
        echo ""
        echo "Commands:"
        echo "  start   - Start all services"
        echo "  stop    - Stop all services"
        echo "  restart - Restart all services"
        echo "  logs    - View service logs"
        echo "  migrate - Run database migrations"
        echo "  urls    - Show service URLs"
        exit 1
        ;;
esac
