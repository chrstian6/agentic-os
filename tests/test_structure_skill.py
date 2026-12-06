"""Folder-structure work routes the project-structure skill to the agents that plan, move and check."""
from runtime import router

SKILL = "shared/project-structure"

STRUCTURE = (
    "reorganize the folder structure of the project",
    "arrange the folder structure following best practices",
    "clean up the repo root, too many files at the top level",
    "audit the project directory layout against best practices",
    "colocate the tests with the code they cover in each folder",
    "organize the folders in this project",
    "clean up the root directory",
    "tidy up the project files",
    "declutter the repo",
    "the src folder is disorganized",
    "split the utils folder, it has 80 files",
    "organize files by domain instead of by type",
    "clean up the repo, the root has too many random files",
    "move the components into feature folders",
    "restructure the codebase directories",
    "restructure the project layout",
    "the app folder has gotten out of hand, can you sort it",
    "group the hooks by feature instead of one hooks dir",
    "our lib dir is a dumping ground",
    "consolidate the scripts directory into subfolders by purpose",
    "reorganize the monorepo packages",
    "flatten the deeply nested folders under app",
    "rearrange the project so each domain has its own folder",
    "standardize our file naming across the src folder",
    "40 markdown files at the top of the project, move them",
    "the components directory needs restructuring",
    "move tests next to the source files they cover",
)

UNRELATED = (
    "add an index to the bids table query", "fix the outbid email template",
    "redesign the settings page layout", "restructure the SQL query to avoid N+1",
    "move the bid button to the right of the price",
    "reorganise the navigation menu items", "reorganize the sql query joins for performance",
    "colocate the redis cache with the api server", "group the orders table by feature flag",
    "split the checkout feature by feature flag rollout",
    "reorganize the dashboard cards by feature priority", "reorganize the settings form fields",
    "group the sidebar nav by feature", "use top-level await in the seed script",
    "the structure of the JSON response is wrong",
    "add a migration to restructure the bids table",
    "clean up the uploaded files in the storage worker",
    "move the bid button below the photo tree on mobile",
    "split the render tree so the price ticker rerenders alone",
    "tidy the decision tree in the pricing engine",
    "reorganize the component tree of the lot page",
    "clean up the root cause analysis notes",
    "clean up the root layout component's providers",
    "move the root route handler to the new auth middleware",
    "split the files tab into two tabs on the jeweler page",
    "organize the user's saved files list by date",
    "arrange the photos in the gallery, files sorted by date",
    "restructure the repository class for the orders domain",
    "move the uploaded files to the new storage bucket",
    "sort the bids list by amount", "group notifications by lot",
)


def test_structure_tasks_load_it_for_analyst_builder_and_reviewer():
    for task in STRUCTURE:
        for agent in ("analyst", "builder", "reviewer"):
            r = router.route(task, agent=agent)
            assert SKILL in r["loaded"], (task, agent, r["loaded"])


def test_unrelated_tasks_do_not_load_it():
    for task in UNRELATED:
        r = router.route(task, agent="builder")
        assert SKILL not in r["loaded"], (task, r["loaded"])


def test_weak_context_gate_counts_a_weak_word_only_beside_a_context_word():
    reg = {"skills": {"x/s": {"agents": [], "triggers": [], "domains": [], "priority": 5,
                              "weak_triggers": ["tidy"], "weak_context": ["folder"]}}}
    hit = router.score("tidy the folder", reg=reg)[0]["x/s"]
    miss = router.score("tidy the pricing card", reg=reg)[0]["x/s"]
    assert hit > 0 and miss == 0, (hit, miss)
