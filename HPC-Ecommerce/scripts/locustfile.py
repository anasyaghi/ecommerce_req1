"""
Requirement #9 -- Stress Testing (>= 100 concurrent users).

A Locust load test that drives the system through the nginx load balancer with a
realistic mix: lots of catalog browsing + periodic checkouts. The goal is to
prove the system serves 100+ concurrent users with no crash and no data loss
(stock is protected by the locking in services.py).

Run headless inside the compose network (no extra host install needed):

    docker compose run --rm --no-deps web1 \
        locust -f scripts/locustfile.py --headless \
        -u 100 -r 20 -t 60s --host http://nginx:80

  -u 100  -> 100 concurrent users
  -r 20   -> ramp up 20 users/second
  -t 60s  -> run for 60 seconds

Or with the web UI from the host (stack up, nginx on :8080):
    locust -f scripts/locustfile.py --host http://localhost:8080
"""

from locust import HttpUser, between, task


class ShopperUser(HttpUser):
    # Think-time between actions, so each user behaves like a person.
    wait_time = between(0.1, 0.5)

    def on_start(self):
        # All simulated shoppers authenticate as the seeded demo user.
        self.client.auth = ("demo", "demo12345")

    @task(10)
    def browse_products(self):
        # Read-heavy traffic -> exercises the Redis cache (#6) + load balancer (#5).
        self.client.get("/api/catalog/products/")

    @task(3)
    def view_product(self):
        self.client.get("/api/catalog/products/1/")

    @task(1)
    def checkout(self):
        # Write traffic -> exercises locking (#7), ACID (#8), concurrency
        # limiting (#2) and the async queue (#3). 503 = load shedding (expected
        # under heavy load), 409 = sold out; both are handled, not crashes.
        with self.client.post(
            "/api/orders/checkout/",
            json={"items": [{"product_id": 3, "quantity": 1}]},
            catch_response=True,
        ) as resp:
            if resp.status_code in (201, 409, 503):
                resp.success()
