def sum_even_numbers(numbers):
    """Return the sum of even numbers in the given list.

    Args:
        numbers (list): A list of numbers (ints or floats).

    Returns:
        int or float: The sum of all even numbers in the list.
    """
    return sum(num for num in numbers if num % 2 == 0)


if __name__ == "__main__":
    example_list = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    result = sum_even_numbers(example_list)
    print(f"Sum of even numbers in {example_list}: {result}")