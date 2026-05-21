.PHONY: build clean prepare

# Build the startheatre server binary
build: prepare
	go build -o startheatre .

# Prepare frontend directory for embedding
prepare:
	@mkdir -p frontend
	@if [ -d ../web/dist ] && [ "$$(ls -A ../web/dist 2>/dev/null)" ]; then \
		cp -r ../web/dist/* frontend/; \
	else \
		touch frontend/.gitkeep; \
	fi

# Clean build artifacts
clean:
	rm -f startheatre
	rm -rf frontend
	mkdir -p frontend
	touch frontend/.gitkeep

# Run the server
run: build
	./startheatre
