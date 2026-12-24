import unittest

from calculations import (
    calculate_emissions,
    allocate_product_emissions,
    simulate_reduction
)


class TestCalculateEmissions(unittest.TestCase):

    def test_normal_emissions(self):
        result = calculate_emissions(10000, 500)

        self.assertEqual(result["electricity_emissions"], 6750)
        self.assertEqual(result["diesel_emissions"], 1340)
        self.assertEqual(result["total_emissions"], 8090)

    def test_zero_consumption(self):
        result = calculate_emissions(0, 0)

        self.assertEqual(result["total_emissions"], 0)

    def test_negative_electricity(self):
        with self.assertRaises(ValueError):
            calculate_emissions(-100, 50)

    def test_negative_diesel(self):
        with self.assertRaises(ValueError):
            calculate_emissions(100, -50)

    def test_missing_value(self):
        with self.assertRaises(ValueError):
            calculate_emissions(None, 50)


class TestAllocateProductEmissions(unittest.TestCase):

    def setUp(self):
        self.products = [
            {
                "product_id": 1,
                "product_name": "Product A",
                "unit": "pieces",
                "production_quantity": 1000,
                "machine_hours": 300
            },
            {
                "product_id": 2,
                "product_name": "Product B",
                "unit": "pieces",
                "production_quantity": 2000,
                "machine_hours": 700
            }
        ]

    def test_machine_hour_allocation(self):
        result = allocate_product_emissions(8090, self.products)

        self.assertEqual(len(result), 2)

        self.assertEqual(
            result[0]["allocated_emissions"], 2427
        )

        self.assertEqual(
            result[1]["allocated_emissions"], 5663
        )

    def test_allocation_shares(self):
        result = allocate_product_emissions(8090, self.products)

        self.assertAlmostEqual(
            result[0]["allocation_ratio"], 0.3
        )

        self.assertAlmostEqual(
            result[1]["allocation_ratio"], 0.7
        )

    def test_empty_product_records(self):
        result = allocate_product_emissions(8090, [])

        self.assertEqual(result, [])

    def test_zero_machine_hours(self):
        products = [
            {
                "product_id": 1,
                "product_name": "Product A",
                "unit": "pieces",
                "production_quantity": 100,
                "machine_hours": 0
            }
        ]

        with self.assertRaises(ValueError):
            allocate_product_emissions(8090, products)

    def test_negative_machine_hours(self):
        products = [
            {
                "product_id": 1,
                "product_name": "Product A",
                "unit": "pieces",
                "production_quantity": 100,
                "machine_hours": -5
            }
        ]

        with self.assertRaises(ValueError):
            allocate_product_emissions(8090, products)

    def test_zero_production_quantity(self):
        products = [
            {
                "product_id": 1,
                "product_name": "Product A",
                "unit": "pieces",
                "production_quantity": 0,
                "machine_hours": 10
            }
        ]

        with self.assertRaises(ValueError):
            allocate_product_emissions(8090, products)


class TestSimulateReduction(unittest.TestCase):

    def test_normal_reduction(self):
        result = simulate_reduction(
            6750,
            1340,
            10,
            5
        )

        self.assertEqual(result["baseline_emissions"], 8090)
        self.assertEqual(result["projected_electricity"], 6075)
        self.assertEqual(result["projected_diesel"], 1273)
        self.assertEqual(result["projected_emissions"], 7348)
        self.assertEqual(result["estimated_savings"], 742)
        self.assertEqual(result["reduction_percent"], 9.17)

    def test_zero_reduction(self):
        result = simulate_reduction(6750, 1340, 0, 0)

        self.assertEqual(result["projected_emissions"], 8090)
        self.assertEqual(result["estimated_savings"], 0)

    def test_full_reduction(self):
        result = simulate_reduction(6750, 1340, 100, 100)

        self.assertEqual(result["projected_emissions"], 0)
        self.assertEqual(result["estimated_savings"], 8090)

    def test_invalid_electricity_reduction(self):
        with self.assertRaises(ValueError):
            simulate_reduction(6750, 1340, 120, 5)

    def test_invalid_diesel_reduction(self):
        with self.assertRaises(ValueError):
            simulate_reduction(6750, 1340, 10, -5)


if __name__ == "__main__":
    unittest.main()