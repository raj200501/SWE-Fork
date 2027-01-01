"""The office tries things out with the trips and rates in data/."""


def sample(number):
    files = load("expenses.files")
    trips = {trip.id: trip for trip in files.load_trips(WORKSPACE + "/data/trips.json")}
    return trips[number], files.load_bank(WORKSPACE + "/data/rates.csv")


def settle(number, *fields, **limits):
    trip, bank = sample(number)

    def run():
        result = load("expenses.settlement").settle_trip(trip, bank, **limits)
        return {field: getattr(result, field) for field in fields}
    return observe(run)


def statement(number, *allowance):
    trip, bank = sample(number)
    module = load("expenses.allowances")
    return observe(module.allowance_statement, trip, module.Allowance(*allowance), bank)


PROBES = {
    "vienna": lambda: settle("T-1", "spent", "refund"),
    "oslo": lambda: settle("T-3", "refund"),
    "vienna_limited": lambda: settle("T-1", "refund", "cut", limits={"meals": 2500}),
    "vienna_allowances": lambda: statement("T-1", "EUR", 3200, 45),
    "oslo_allowances": lambda: statement("T-3", "NOK", 40000, 350),
    "coffee": lambda: observe(load("expenses.repeats").find_repeats, [sample("T-2")[0]]),
}
