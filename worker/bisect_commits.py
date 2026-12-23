def first_bad(commits, is_bad):
    # commits[0] is known to be good and commits[-1] is known to be bad
    low = 0
    high = len(commits) - 1
    while high - low > 1:
        middle = (low + high) // 2
        if is_bad(commits[middle]):
            high = middle
        else:
            low = middle
    return commits[high]
